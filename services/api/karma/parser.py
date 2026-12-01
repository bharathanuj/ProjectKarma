import io,re,subprocess,tempfile,zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from typing import Protocol
from pypdf import PdfReader
from .files import DocumentError

class Parser(Protocol):
    def parse(self,data:bytes,filename:str)->list[dict]:...
class OCR(Protocol):
    def read_page(self,path:Path,number:int,work:Path)->str:...
class TesseractOCR:
    def __init__(self, languages='eng'):
        self.languages = languages
    def read_page(self,path,number,work):
        prefix=work/f'page-{number}'
        image = prefix.with_suffix('.png')
        try:
            subprocess.run(['pdftoppm','-f',str(number),'-l',str(number),'-scale-to','2000','-singlefile','-png',str(path),str(prefix)],check=True,capture_output=True,timeout=90)
            result=subprocess.run(['tesseract',str(image),'stdout','-l',self.languages,'--psm','3'],check=True,capture_output=True,timeout=90)
            return result.stdout.decode('utf-8',errors='replace')
        finally:
            image.unlink(missing_ok=True)
class DocumentParser:
    def __init__(self,ocr=None):self.ocr=ocr or TesseractOCR()
    def parse(self,data,filename):
        if filename.lower().endswith('.docx'):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                root=ET.fromstring(z.read('word/document.xml'))
                ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                paragraphs=[''.join(n.itertext()) for n in []]
                paragraphs=[''.join(t.text or '' for t in p.findall('.//w:t',ns)) for p in root.findall('.//w:p',ns)]
                return [{'number':i+1,'text':p,'method':'docx_paragraph'} for i,p in enumerate(paragraphs) if p.strip()]
        reader=PdfReader(io.BytesIO(data));result=[]
        with tempfile.TemporaryDirectory(prefix='karma-parse-') as tmp:
            work=Path(tmp);source=work/'source.pdf';source.write_bytes(data)
            for i,p in enumerate(reader.pages):
                text=p.extract_text() or '';method='embedded_text'
                if len(re.sub(r'\s','',text))<30:
                    try:text=self.ocr.read_page(source,i+1,work);method='ocr_tesseract'
                    except (subprocess.SubprocessError,FileNotFoundError) as e:raise DocumentError(f'Page {i+1} requires OCR, but OCR could not complete') from e
                result.append({'number':i+1,'text':text,'method':method})
        return result
