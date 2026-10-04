import io, zipfile
from pathlib import PurePosixPath
from pypdf import PdfReader

class DocumentError(ValueError): pass

def validate(data,filename):
    suffix=PurePosixPath(filename).suffix.lower()
    if suffix=='.pdf':
        if not data.startswith(b'%PDF-'): raise DocumentError('The file is not a valid PDF')
        try:
            reader=PdfReader(io.BytesIO(data))
            if reader.is_encrypted: raise DocumentError('Remove the PDF password before uploading')
            if not 0<len(reader.pages)<=2000: raise DocumentError('PDF must contain between 1 and 2,000 pages')
        except DocumentError: raise
        except Exception as e: raise DocumentError('This PDF could not be read; upload an uncorrupted copy') from e
        return 'application/pdf'
    if suffix=='.docx':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                safe_members(z,10000,100*1024*1024)
                if 'word/document.xml' not in z.namelist(): raise DocumentError('Invalid DOCX')
                if any('vbaProject' in x for x in z.namelist()): raise DocumentError('Macro-enabled documents are not supported')
        except zipfile.BadZipFile as e: raise DocumentError('Invalid DOCX') from e
        return 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    raise DocumentError('Upload a PDF or DOCX agreement')

def safe_members(z,max_files=500,max_size=400*1024*1024):
    files=[f for f in z.infolist() if not f.is_dir()]
    if len(files)>max_files or sum(f.file_size for f in files)>max_size: raise DocumentError('Archive exceeds processing limits')
    for f in files:
        p=PurePosixPath(f.filename)
        if p.is_absolute() or '..' in p.parts or '\\' in f.filename or ':' in f.filename or (f.external_attr>>16)&0o170000==0o120000: raise DocumentError('Unsafe archive entry')
        if f.flag_bits&1: raise DocumentError('Encrypted archives are not supported')
        if f.file_size>50*1024*1024 or f.file_size/max(1,f.compress_size)>200: raise DocumentError('Archive entry exceeds processing limits')
    return files
