import re
from pathlib import Path
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT

ROOT=Path(__file__).resolve().parent
SRC=ROOT/'二代玩偶硬件功能需求说明.md'
OUT=ROOT/'二代玩偶硬件功能需求说明.docx'

def fontstyle(style,size,bold=False):
    style.font.name='Microsoft YaHei';style.font.size=Pt(size);style.font.bold=bold;style.font.italic=False;style.font.underline=False;style.font.color.rgb=RGBColor(0,0,0)
    style.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Microsoft YaHei')
    style.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:ascii'),'Calibri')

def inline(p,text):
    for token in re.split(r'(\*\*.*?\*\*|`[^`]+`|\[[^]]+\]\([^)]+\))',text):
        if not token:continue
        m=re.fullmatch(r'\[([^]]+)\]\(([^)]+)\)',token)
        if m:
            rid=p.part.relate_to(m[2],RT.HYPERLINK,is_external=True)
            link=OxmlElement('w:hyperlink');link.set(qn('r:id'),rid)
            r=OxmlElement('w:r');rp=OxmlElement('w:rPr');c=OxmlElement('w:color');c.set(qn('w:val'),'000000');rp.append(c)
            u=OxmlElement('w:u');u.set(qn('w:val'),'single');rp.append(u);r.append(rp);t=OxmlElement('w:t');t.text=m[1];r.append(t);link.append(r);p._p.append(link)
        elif token.startswith('**'):p.add_run(token[2:-2]).bold=True
        elif token.startswith('`'):p.add_run(token[1:-1])
        else:p.add_run(token)

def table(doc,lines):
    parsed=[[x.strip() for x in l.strip().strip('|').split('|')] for l in lines]
    parsed=[r for r in parsed if not all(re.fullmatch(r'[-: ]+',v) for v in r)]
    n=len(parsed[0]);t=doc.add_table(rows=0,cols=n);t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    widths=[1.4,3.0,2.6] if n==3 else [1.55,5.45]
    for rownum,values in enumerate(parsed):
        cells=t.add_row().cells
        trPr=cells[0]._tc.getparent().get_or_add_trPr();cant=OxmlElement('w:cantSplit');trPr.append(cant)
        if rownum==0:
            repeat=OxmlElement('w:tblHeader');trPr.append(repeat)
        for col,(cell,value) in enumerate(zip(cells,values)):
            cell.width=Inches(widths[col]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tcPr=cell._tc.get_or_add_tcPr();marg=OxmlElement('w:tcMar')
            for name,val in [('top',70),('bottom',70),('left',85),('right',85)]:
                el=OxmlElement('w:'+name);el.set(qn('w:w'),str(val));el.set(qn('w:type'),'dxa');marg.append(el)
            tcPr.append(marg)
            if rownum==0:
                shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'EDEDED');tcPr.append(shade)
            p=cell.paragraphs[0];p.paragraph_format.space_after=Pt(1);p.paragraph_format.space_before=Pt(1);p.paragraph_format.line_spacing=Pt(14)
            p.paragraph_format.keep_with_next=(rownum==0)
            snap=OxmlElement('w:snapToGrid');snap.set(qn('w:val'),'0');p._p.get_or_add_pPr().append(snap)
            inline(p,value)
            for r in p.runs:r.font.size=Pt(10.5);r.bold=(rownum==0)
    borders=OxmlElement('w:tblBorders')
    for edge in ['top','bottom','left','right','insideH','insideV']:
        el=OxmlElement('w:'+edge);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'C8C8C8');borders.append(el)
    t._tbl.tblPr.append(borders)
    p=doc.add_paragraph();p.paragraph_format.space_after=Pt(1);p.paragraph_format.space_before=Pt(0);p.paragraph_format.line_spacing=0.4

def main():
    doc=Document();sec=doc.sections[0]
    sec.page_width=Inches(8.5);sec.page_height=Inches(11)
    sec.top_margin=Inches(.7);sec.bottom_margin=Inches(.65);sec.left_margin=Inches(.75);sec.right_margin=Inches(.75)
    fontstyle(doc.styles['Normal'],11)
    normal=doc.styles['Normal'].paragraph_format;normal.line_spacing=Pt(16);normal.space_after=Pt(5)
    for el in list(sec._sectPr.findall(qn('w:docGrid'))):sec._sectPr.remove(el)
    for name,size in [('Title',20),('Subtitle',10.5),('Heading 1',14),('Heading 2',11.5)]:fontstyle(doc.styles[name],size,name!='Subtitle')
    for name in ['Heading 1','Heading 2']:
        f=doc.styles[name].paragraph_format;f.space_before=Pt(10);f.space_after=Pt(5);f.keep_with_next=True
    doc.styles['Title'].paragraph_format.space_after=Pt(6)
    doc.styles['Subtitle'].paragraph_format.space_after=Pt(12)
    # No decorative title rules, title borders or theme heading color.
    footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run('二代玩偶硬件需求  |  ')
    fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)
    for run in footer.runs:run.font.size=Pt(8.5)
    lines=SRC.read_text(encoding='utf-8').splitlines();i=0
    while i<len(lines):
        line=lines[i].strip()
        if not line:i+=1;continue
        if line.startswith('|'):
            group=[]
            while i<len(lines) and lines[i].strip().startswith('|'):group.append(lines[i]);i+=1
            table(doc,group);continue
        if line.startswith('# '):doc.add_paragraph(line[2:],'Title')
        elif line.startswith('## '):doc.add_paragraph(line[3:],'Heading 1')
        elif line.startswith('### '):doc.add_paragraph(line[4:],'Heading 2')
        elif line.startswith('版本 '):doc.add_paragraph(line,'Subtitle')
        elif line.startswith('- '):
            p=doc.add_paragraph();p.paragraph_format.left_indent=Inches(.12);inline(p,'• '+line[2:])
        else:
            p=doc.add_paragraph();inline(p,line)
        i+=1
    doc.core_properties.title='二代玩偶硬件功能需求说明';doc.core_properties.subject='CI13语音识别 独立MCU检索 SD文本库 端侧TTS'
    doc.core_properties.author='AITOY';doc.core_properties.keywords='二代 离线 文本数据库 硬件需求'
    for style in doc.styles:
        for el in style.element.xpath('.//w:pBdr'):el.getparent().remove(el)
    for p in doc.paragraphs:
        for el in p._p.xpath('.//w:pBdr'):el.getparent().remove(el)
        snap=OxmlElement('w:snapToGrid');snap.set(qn('w:val'),'0');p._p.get_or_add_pPr().append(snap)
    doc.save(OUT);print(OUT)

if __name__=='__main__':main()
