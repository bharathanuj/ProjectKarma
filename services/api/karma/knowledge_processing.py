"""Page-level document processing for the local Knowledge Base worker."""

import io
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import wrap
import unicodedata

from pypdf import PdfReader

from .files import DocumentError
from .parser import TesseractOCR


# Start with Indian scripts used by the Knowledge Base. A source-language
# hint resolves languages such as Hindi and Marathi that share a script.
LANGUAGES = {
    'eng': ('eng_Latn', 'LATIN'),
    'hin': ('hin_Deva', 'DEVANAGARI'),
    'mar': ('mar_Deva', 'DEVANAGARI'),
    'ben': ('ben_Beng', 'BENGALI'),
    'guj': ('guj_Gujr', 'GUJARATI'),
    'pan': ('pan_Guru', 'GURMUKHI'),
    'tam': ('tam_Taml', 'TAMIL'),
    'tel': ('tel_Telu', 'TELUGU'),
    'kan': ('kan_Knda', 'KANNADA'),
    'mal': ('mal_Mlym', 'MALAYALAM'),
    'ori': ('ory_Orya', 'ORIYA'),
    'urd': ('urd_Arab', 'ARABIC'),
}
SCRIPT_LANGUAGES = {script: code for code, (_, script) in reversed(LANGUAGES.items())}


def language_for(text, hint):
    counts = {}
    for char in text:
        if char.isalpha():
            script = unicodedata.name(char, '').split(' ', 1)[0]
            if script not in ('LATIN', 'FULLWIDTH'):
                counts[script] = counts.get(script, 0) + 1
    if not counts:
        return 'eng'
    script = max(counts, key=counts.get)
    if hint in LANGUAGES and LANGUAGES[hint][1] == script:
        return hint
    return SCRIPT_LANGUAGES.get(script, 'unsupported')


class IndicTranslator:
    def __init__(self):
        self.model = None

    def translate(self, text, language):
        import torch

        if self.model is None:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
            from IndicTransToolkit.processor import IndicProcessor

            name = 'ai4bharat/indictrans2-indic-en-dist-200M'
            revision = os.environ.get('KARMA_INDIC_MODEL_REVISION', 'd66a2122ad6d28184f3dc3797b652bd80ae3f65f')
            if not re.fullmatch(r'[0-9a-f]{40}', revision):
                raise ValueError('Use an exact IndicTrans2 model commit SHA')
            self.tokenizer = AutoTokenizer.from_pretrained(name, revision=revision, trust_remote_code=True)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(name, revision=revision, trust_remote_code=True, use_safetensors=True).eval()
            self.processor = IndicProcessor(inference=True)

        sentences = re.split(r'(?<=[।॥.!?])\s+', text)
        parts = [part for sentence in sentences for part in wrap(sentence, width=200)]
        translated = []
        for start in range(0, len(parts), 4):
            batch = self.processor.preprocess_batch(
                parts[start:start + 4], src_lang=LANGUAGES[language][0], tgt_lang='eng_Latn',
            )
            inputs = self.tokenizer(batch, padding=True, return_tensors='pt')
            with torch.inference_mode():
                tokens = self.model.generate(**inputs, max_new_tokens=512, num_beams=2)
            decoded = self.tokenizer.batch_decode(tokens, skip_special_tokens=True)
            translated.extend(self.processor.postprocess_batch(decoded, lang='eng_Latn'))
        return ' '.join(translated).strip()


def processed_pages(data, hint, language_packs, translator, completed):
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted or not 0 < len(reader.pages) <= 2000:
        raise DocumentError('Use an unencrypted PDF with 1 to 2,000 pages')

    ocr_languages = language_packs if hint == 'auto' else '+'.join(dict.fromkeys(('eng', hint)))
    ocr = TesseractOCR(ocr_languages)
    with TemporaryDirectory(prefix='karma-knowledge-') as directory:
        work = Path(directory)
        source = work / 'source.pdf'
        for number, pdf_page in enumerate(reader.pages, 1):
            if number in completed:
                continue
            original = (pdf_page.extract_text() or '').strip()
            method = 'embedded_text'
            if len(re.sub(r'\s', '', original)) < 30:
                method = 'ocr_tesseract'
                if not source.exists():
                    source.write_bytes(data)
                original = ocr.read_page(source, number, work).strip() or original
            if not original and len(pdf_page.images):
                raise DocumentError(f'Page {number} has images but no readable text after OCR')
            blocks = []
            for line in original.splitlines():
                if not line.strip():
                    continue
                language = language_for(line, hint)
                if blocks and blocks[-1][0] == language:
                    blocks[-1][1].append(line)
                else:
                    blocks.append((language, [line]))
            english = []
            for language, lines in blocks:
                block = '\n'.join(lines)
                if language == 'unsupported':
                    raise DocumentError(f'Page {number} uses an unsupported script')
                translation = block if language == 'eng' else translator.translate(block, language)
                if not translation:
                    raise DocumentError(f'Page {number} could not be translated')
                english.append(translation)
            languages = sorted({language for language, _ in blocks})
            yield number, original, '\n'.join(english), method, ', '.join(languages)
