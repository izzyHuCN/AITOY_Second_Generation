"""Canonical rasterizer with a native Word PDF fallback on Windows without bundled LO."""
import hashlib,importlib.util,json,os,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DOC=ROOT/'二代玩偶硬件功能需求说明.docx'
PDF=ROOT/'qa/hardware-requirements.pdf'
SKILL=Path('C:/Users/26922/.codex/plugins/cache/openai-primary-runtime/documents/26.1105.12137/skills/documents')
BUNDLE=Path('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1105-1297-0_26.1105.1297.0_x64__3k8sg7r9htsxt/dependencies')
def main():
    assert PDF.is_file() and PDF.stat().st_size>0
    temp=ROOT/'qa/tmp';temp.mkdir(parents=True,exist_ok=True)
    os.environ.update(TMP=str(temp),TEMP=str(temp),PATH=str(BUNDLE/'native/poppler/bin')+os.pathsep+os.environ['PATH'])
    tempfile.tempdir=str(temp)
    spec=importlib.util.spec_from_file_location('canonical_docx_renderer',SKILL/'render_docx.py')
    r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
    r.convert_to_pdf=lambda *a,**kw:(str(PDF),'Native Word isolated process exported this unchanged DOCX; bundled Windows LibreOffice is unavailable.')
    pages_dir=ROOT/'qa'/('pages-'+hashlib.sha256(DOC.read_bytes()).hexdigest()[:10])
    paths=r.rasterize(str(DOC),str(pages_dir),150,False,False)
    result={'docx_sha256':hashlib.sha256(DOC.read_bytes()).hexdigest(),'pdf_sha256':hashlib.sha256(PDF.read_bytes()).hexdigest(),'render_engine':'Microsoft Word native isolated process then packaged render_docx.py rasterizer','reason':'canonical renderer first attempt failed: LibreOffice soffice.exe not on PATH; no bundled Windows LibreOffice','page_count':len(paths),'pages':list(paths),'visual_review':'pending'}
    (ROOT/'qa/render-manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'pages':len(paths),'directory':str(pages_dir)},ensure_ascii=False))
if __name__=='__main__':main()
