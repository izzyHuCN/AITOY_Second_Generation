from pathlib import Path
import re,json
from docx import Document
from docx.shared import Inches,Pt,RGBColor,Cm
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
BASE=Path(__file__).resolve().parent

def font(run,size=11,bold=False):
    run.font.name='Microsoft YaHei';run.font.size=Pt(size);run.bold=bold;run.font.color.rgb=RGBColor(0,0,0)
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'微软雅黑')
def inline(p,text,size=11,white=False):
    token=r'(\[[^\]]+\]\(https?://[^)]+\)|\*\*.+?\*\*)'
    for s in re.split(token,text):
        if not s:continue
        m=re.fullmatch(r'\[([^\]]+)\]\((https?://[^)]+)\)',s)
        if m:
            link=OxmlElement('w:hyperlink');link.set(qn('r:id'),p.part.relate_to(m[2],RT.HYPERLINK,is_external=True));r=OxmlElement('w:r');pr=OxmlElement('w:rPr');rf=OxmlElement('w:rFonts');rf.set(qn('w:ascii'),'Microsoft YaHei');rf.set(qn('w:eastAsia'),'微软雅黑');pr.append(rf);color=OxmlElement('w:color');color.set(qn('w:val'),'000000');pr.append(color);under=OxmlElement('w:u');under.set(qn('w:val'),'single');pr.append(under);sz=OxmlElement('w:sz');sz.set(qn('w:val'),str(int(size*2)));pr.append(sz);r.append(pr);t=OxmlElement('w:t');t.text=m[1];r.append(t);link.append(r);p._p.append(link)
        else:
            bold=s.startswith('**') and s.endswith('**');r=p.add_run(s[2:-2] if bold else s);font(r,size,bold)
            if white:r.font.color.rgb=RGBColor(255,255,255)

def table(doc,lines):
    records=[[x.strip() for x in line.strip().strip('|').split('|')] for line in lines]
    records=[r for r in records if not all(re.fullmatch(r':?-+:?',s) for s in r)]
    n=len(records[0]);widths=([11.0,6.0] if records[0][0].startswith('容量示例') else [4.3,12.7]) if n==2 else [3.4,6.7,6.9]
    t=doc.add_table(rows=0,cols=n);t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    pr=t._tbl.tblPr;borders=OxmlElement('w:tblBorders')
    for name in ['top','left','bottom','right','insideH','insideV']:
        b=OxmlElement('w:'+name);b.set(qn('w:val'),'single');b.set(qn('w:sz'),'5');b.set(qn('w:color'),'D9D9D9');borders.append(b)
    pr.append(borders)
    for j,w in enumerate(widths):t.columns[j].width=Cm(w)
    for rowno,record in enumerate(records):
        row=t.add_row();row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        if rowno==0:row._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        for j,value in enumerate(record):
            c=row.cells[j];c.width=Cm(widths[j]);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cp=c._tc.get_or_add_tcPr();marg=OxmlElement('w:tcMar')
            for side,val in [('top','75'),('bottom','75'),('left','95'),('right','95')]:
                el=OxmlElement('w:'+side);el.set(qn('w:w'),val);el.set(qn('w:type'),'dxa');marg.append(el)
            cp.append(marg);shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'333333' if rowno==0 else 'F5F5F5' if rowno%2==0 else 'FFFFFF');cp.append(shade)
            p=c.paragraphs[0];p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=1.1
            inline(p,value,10.5,white=rowno==0)
            if rowno==0:
                for run in p.runs:run.bold=True
    doc.add_paragraph().paragraph_format.space_after=Pt(1)

def main():
    doc=Document();s=doc.sections[0];s.page_width=Inches(8.5);s.page_height=Inches(11);s.top_margin=Inches(.65);s.bottom_margin=Inches(.65);s.left_margin=Inches(.9);s.right_margin=Inches(.9)
    # 6.7in text width, 17.0cm table width; all pages use the same baseline.
    normal=doc.styles['Normal'];normal.font.name='Microsoft YaHei';normal.font.size=Pt(11);normal.font.color.rgb=RGBColor(0,0,0);normal._element.rPr.rFonts.set(qn('w:eastAsia'),'微软雅黑');normal.paragraph_format.line_spacing=1.12;normal.paragraph_format.space_after=Pt(7)
    for elem in list(doc.styles.element.xpath('.//w:pBdr')):elem.getparent().remove(elem)
    for name,size in [('Title',21),('Heading 1',15),('Heading 2',12)]:
        st=doc.styles[name];st.font.name='Microsoft YaHei';st.font.size=Pt(size);st.font.color.rgb=RGBColor(0,0,0);st._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'微软雅黑');st.paragraph_format.space_after=Pt(10)
    footer=s.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT;r=footer.add_run('AIToy · 硬件对接 V1.0   ');font(r,9)
    for name in ['PAGE','NUMPAGES']:
        f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),name);footer._p.append(f)
        if name=='PAGE':font(footer.add_run(' / '),9)
    text=(BASE/'二代硬件对接说明.md').read_text(encoding='utf8');lines=text.splitlines();i=0;sections=0
    while i<len(lines):
        line=lines[i].strip()
        if not line:i+=1;continue
        if line.startswith('# '):
            p=doc.add_paragraph(style='Title');inline(p,line[2:],21);i+=1;continue
        if line.startswith('## '):
            sections+=1
            if sections>1:doc.add_page_break()
            p=doc.add_paragraph(style='Heading 1');inline(p,line[3:],15);i+=1;continue
        if line.startswith('|'):
            block=[]
            while i<len(lines) and lines[i].strip().startswith('|'):block.append(lines[i]);i+=1
            table(doc,block);continue
        p=doc.add_paragraph();inline(p,line);i+=1
    doc.core_properties.title='二代英文节日故事玩偶：硬件对接说明';doc.core_properties.subject='文本故事实时TTS、完整BGM、共用资源与内置电池Type-C充电';doc.core_properties.author='AIToy';doc.core_properties.keywords='ESP32-S3;TF;ASR;TTS;Type-C'
    for elem in list(doc.element.xpath('.//w:pBdr')):elem.getparent().remove(elem)
    dest=BASE/'二代硬件对接说明.docx';doc.save(dest);print(json.dumps({'docx':str(dest),'sections':sections,'tables':len(doc.tables),'paragraphs':len(doc.paragraphs)},ensure_ascii=False))
if __name__=='__main__':main()
