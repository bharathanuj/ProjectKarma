"""Read explicitly supplied source files and create a local intake inventory."""
import sys,zipfile,hashlib,json,io
from pathlib import Path
from pypdf import PdfReader
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'services/api'))
from karma.files import safe_members
pdf,archive,out=map(Path,sys.argv[1:4]);out.mkdir(parents=True,exist_ok=True)
r=PdfReader(pdf);pages=[{'page':i+1,'text':p.extract_text() or ''} for i,p in enumerate(r.pages)]
(out/'agreement-extracted-pages.json').write_text(json.dumps(pages,ensure_ascii=False,indent=2))
items=[];seen={}
with zipfile.ZipFile(archive) as z:
 for f in safe_members(z):
  data=z.read(f);checksum=hashlib.sha256(data).hexdigest();item={'filename':f.filename,'size':len(data),'checksum':checksum,'duplicate_of':seen.get(checksum),'status':'PENDING_REVIEW','authority':None,'jurisdiction':None,'effective_from':None,'source_url':None}
  seen.setdefault(checksum,f.filename)
  if f.filename.lower().endswith('.pdf'):
   try:
    p=PdfReader(io.BytesIO(data));item['pages']=len(p.pages);item['cover_excerpt']=(p.pages[0].extract_text() or '')[:1500]
    if not item['cover_excerpt'].strip():item['issue']='Cover requires OCR review'
   except Exception as e:item['issue']='PDF parsing failed: '+type(e).__name__
  else:item['issue']='Spreadsheet/reference attachment requires separate review'
  items.append(item)
summary={'agreement':{'filename':pdf.name,'pages':len(pages),'checksum':hashlib.sha256(pdf.read_bytes()).hexdigest(),'cover':pages[0]['text']},'knowledge':{'file_count':len(items),'pdf_count':sum(x['filename'].lower().endswith('.pdf') for x in items),'spreadsheet_count':sum(x['filename'].lower().endswith('.xls') for x in items),'duplicates':[{'file':x['filename'],'same_bytes_as':x['duplicate_of']} for x in items if x['duplicate_of']],'manifest_present':any(Path(x['filename']).name in ['manifest.json','manifest.csv'] for x in items)},'documents':items}
(out/'intake-inventory.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False))
print(json.dumps({k:v for k,v in summary.items() if k!='documents'},indent=2))
