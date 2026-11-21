"""Packaged DOCX renderer with native Word PDF conversion on this Windows host.
No bundled LibreOffice is supplied on Windows; do not launch desktop LibreOffice.
Only this task's document is opened, in a hidden dedicated Word automation instance.
"""
from pathlib import Path
import importlib.util,subprocess,os,sys
BASE=Path(__file__).resolve().parent
DEP=Path('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1112-737-0_26.1112.737.0_x64__3k8sg7r9htsxt/dependencies')
SKILL=Path('C:/Users/26922/.codex/plugins/cache/openai-primary-runtime/documents/26.1112.11217/skills/documents')
poppler=DEP/'native/poppler/Library/bin'
if not (poppler/'pdftoppm.exe').is_file():poppler=DEP/'native/poppler/bin'
os.environ['PATH']=str(poppler)+os.pathsep+os.environ.get('PATH','')
spec=importlib.util.spec_from_file_location('packaged_renderer',SKILL/'render_docx.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
def convert_to_pdf(input_path,user_profile,convert_tmp_dir,stem,verbose=False):
    dest=Path(convert_tmp_dir)/(stem+'.pdf')
    command=[str(DEP/'native/powershell/pwsh.exe'),'-NoProfile','-File',str(BASE/'export_word_pdf.ps1'),'-InputDoc',str(Path(input_path).resolve()),'-OutputPdf',str(dest.resolve())]
    p=subprocess.run(command,capture_output=True,text=True,encoding='utf8',timeout=90)
    debug='Native hidden Word PDF export;bundled Poppler rasterization\n'+p.stdout+p.stderr
    (BASE/'render-word.log').write_text(debug,encoding='utf8')
    if p.returncode or not dest.is_file():return '',debug
    return str(dest),debug
module.convert_to_pdf=convert_to_pdf
sys.argv=[str(SKILL/'render_docx.py'),str(BASE/'二代硬件对接说明.docx'),'--output_dir',str(BASE/'rendered-final'),'--dpi','120','--emit_pdf']
module.main()
