"""Figures, manuscript text, and an editable Word report from calculated results."""
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
import math

import numpy as np


def number(value, digits=2):
    value = Decimal(str(float(value))).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return f'{value:.{digits}f}'.replace('-', '−')


def rate(n, denominator):
    return f'{n}/{denominator} ({number(100*n/denominator,1)}%)'


def p_text(value):
    return 'p < 0.001' if value < .001 else f'p = {number(value,3)}'


def miss_groups(d, tool=0):
    """Group the source's missed-item TEXT, without inventing error-level identities."""
    counter = Counter()
    for row in d.loc[(d.tool == tool) & d.missed.gt(0)].itertuples():
        counter[row.missed_item] += int(row.missed)
    return sorted(counter.items(), key=lambda pair:(pair[0] != 'Setup Beams',pair[0]))


def join_english(parts):
    if len(parts)<2:
        return ''.join(parts)
    if len(parts)==2:
        return ' and '.join(parts)
    return ', '.join(parts[:-1])+', and '+parts[-1]


def manuscript_text(r,d):
    a,b=r['overall']['Manual'],r['overall']['Tool-assisted']
    m,l=r['models']['seconds'],r['models']['log_seconds']
    first=(f"All {r['design']['reviews']} assigned reviews were completed, with {a['reviews']} reviews per method. "
           'Individual review times and seeded-error detection results are provided in Supplementary Table S2. '
           f"Mean review time was {number(a['mean_seconds']/60)} ± {number(a['sd_seconds']/60)} min for manual review "
           f"and {number(b['mean_seconds']/60)} ± {number(b['sd_seconds']/60)} min for tool-assisted review. "
           f"Corresponding medians were {number(a['median_seconds']/60)} min (IQR, {number(a['q25_seconds']/60)}–{number(a['q75_seconds']/60)}) "
           f"and {number(b['median_seconds']/60)} min (IQR, {number(b['q25_seconds']/60)}–{number(b['q75_seconds']/60)}) (Figure 3a). "
           'In the exploratory model adjusting for case and checker, the adjusted mean difference in review time '
           f"for tool-assisted versus manual review was {number(m['difference_minutes'])} min "
           f"(95% CI, {number(m['ci95_low_minutes'])} to {number(m['ci95_high_minutes'])}; {p_text(m['p_two_sided'])}). "
           f"The log-transformed sensitivity analysis yielded a time ratio of {number(l['time_ratio'])} "
           f"(95% CI, {number(l['ratio_ci95_low'])}–{number(l['ratio_ci95_high'])}).")
    second=(f"Manual review detected {a['detected']} of {a['opportunities']} seeded-error opportunities "
            f"({number(a['detection_percent'],1)}%), compared with {b['detected']} of {b['opportunities']} "
            f"({number(b['detection_percent'],1)}%) during tool-assisted review. Case-level detection results are shown in Figure 3b. "
            f"All introduced errors were detected in {a['complete_reviews']} of {a['reviews']} manual reviews "
            f"and {b['complete_reviews']} of {b['reviews']} tool-assisted reviews.")
    for tool, s, name in [(0,a,'manual-review'),(1,b,'tool-assisted-review')]:
        if s['missed']:
            groups=[f'{item.replace("Min Spot (10^6 NP/fx)","Min Spot")} (n = {n})' for item,n in miss_groups(d,tool)]
            second+=f" The {s['missed']} {name} misses involved {join_english(groups)}."
    return [first,second]


def make_figure(d, output, seed):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.labelsize':9,
                         'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':8.5,
                         'axes.linewidth':.8,'xtick.major.width':.8,'ytick.major.width':.8,
                         'pdf.fonttype':42,'svg.fonttype':'none','figure.facecolor':'white','savefig.facecolor':'white'})
    colors=['#4C72B0','#DD8452']
    cases=sorted(d.case.unique())
    height=max(3.8,.35*len(cases)+1)
    fig,(a,b)=plt.subplots(1,2,figsize=(7.5,height),gridspec_kw={'width_ratios':[1,1.2]})
    fig.subplots_adjust(left=.085,right=.985,bottom=.19,top=.925,wspace=.55)
    values=[d.loc[d.tool==t,'minutes'].to_numpy() for t in [0,1]]
    boxes=a.boxplot(values,positions=[0,1],widths=.4,patch_artist=True,showfliers=False,
                    medianprops={'color':'#333333','linewidth':1.3},
                    boxprops={'edgecolor':'#444444','linewidth':1},
                    whiskerprops={'color':'#444444','linewidth':1},capprops={'color':'#444444','linewidth':1})
    rng=np.random.default_rng(seed)
    for t,(box,values_t) in enumerate(zip(boxes['boxes'],values)):
        box.set(facecolor=colors[t],alpha=.45)
        a.scatter(t+rng.uniform(-.1,.1,len(values_t)),values_t,s=30,color=colors[t],
                  edgecolors='white',linewidths=.6,zorder=3)
    a.set_xticks([0,1],[f'Manual\n(n = {len(values[0])})',f'Tool-assisted\n(n = {len(values[1])})'])
    a.set_ylabel('Review time (min)');a.set_xlim(-.55,1.55)
    upper=max(13,math.ceil(d.minutes.max()+1));a.set_ylim(0,upper)
    a.set_yticks(np.arange(0,upper,2))
    labels=[]
    for i,case in enumerate(cases):
        counts=[]
        for tool in [0,1]:
            g=d[(d.case==case)&(d.tool==tool)]
            counts.append((int(g.detected.sum()),int(g.seeded.sum())))
        labels.append(f'{case} ({counts[0][1]})')
        rates=[100*n/den for n,den in counts]; ys=[i-.095,i+.095]
        b.plot(rates,ys,color='#AAAAAA',linewidth=.9,zorder=1)
        for t in [0,1]:
            b.scatter(rates[t],ys[t],color=colors[t],s=37,marker=['o','s'][t],
                      edgecolors='white',linewidths=.5,zorder=3,
                      label=['Manual','Tool-assisted'][t] if i==0 else None)
    b.set_yticks(range(len(cases)),labels);b.set_ylim(len(cases)-.4,-.6)
    b.set_xlim(-2,105);b.set_xticks([0,25,50,75,100])
    b.set_xlabel('Seeded-error detection (%)');b.set_ylabel('Case (opportunities per method)',labelpad=7)
    b.legend(frameon=False,loc='upper left',borderaxespad=.8,handletextpad=.4,labelspacing=.55)
    for ax,axis,title in [(a,'y','(a) Review time'),(b,'x','(b) Seeded-error detection')]:
        ax.spines[['top','right']].set_visible(False)
        ax.grid(axis=axis,linestyle='--',linewidth=.5,color='#B0B0B0',alpha=.6)
        ax.set_axisbelow(True);ax.tick_params(length=3.5)
        ax.text(0,1.035,title,transform=ax.transAxes,ha='left',va='bottom',fontsize=10,fontweight='normal')
    for ext in ['png','svg']:
        fig.savefig(output/f'Figure3_review_performance.{ext}',dpi=600)
    plt.close(fig)
    (output/'Figure_captions.txt').write_text('Figure 3. Review performance with manual and tool-assisted methods.\n',encoding='utf-8')


class WordReport:
    def __init__(self):
        from docx import Document
        from docx.shared import Inches, Pt, RGBColor
        from docx.oxml.ns import qn
        self.doc=Document()
        sec=self.doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11)
        sec.top_margin=sec.bottom_margin=Inches(.65)
        sec.left_margin=sec.right_margin=Inches(.7)
        sec.footer_distance=sec.header_distance=Inches(.25)
        for name,size,bold in [('Normal',11,False),('Title',17,False),('Heading 1',12,True),('Heading 2',11,True),('Caption',10,False)]:
            st=self.doc.styles[name];st.font.name='Times New Roman';st.font.size=Pt(size)
            st.font.bold=bold;st.font.color.rgb=RGBColor(0,0,0)
            st._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Arial Unicode MS')
            ppr=st._element.find(qn('w:pPr'))
            if ppr is not None:
                for e in list(ppr):
                    if e.tag==qn('w:pBdr'):ppr.remove(e)
            st.paragraph_format.space_after=Pt(6);st.paragraph_format.line_spacing=1.1
            if name.startswith('Heading'):
                st.paragraph_format.space_before=Pt(8);st.paragraph_format.keep_with_next=True

    @staticmethod
    def font(run,size=None,bold=None):
        from docx.shared import Pt,RGBColor
        from docx.oxml.ns import qn
        run.font.name='Times New Roman';run.font.color.rgb=RGBColor(0,0,0)
        run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Arial Unicode MS')
        if size is not None:run.font.size=Pt(size)
        if bold is not None:run.font.bold=bold

    def para(self,text='',style=None,size=None,after=6,keep=False):
        from docx.shared import Pt
        p=self.doc.add_paragraph(style=style);p.paragraph_format.space_after=Pt(after)
        p.paragraph_format.keep_with_next=keep;self.font(p.add_run(text),size)
        return p

    def heading(self,text):return self.para(text,'Heading 1',after=5)

    def note(self,text):
        p=self.para(text,size=9.5,after=5);p.paragraph_format.line_spacing=1.05

    def table(self,headers,rows,widths,size=10,left_cols=()):
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Inches,Pt
        t=self.doc.add_table(rows=1,cols=len(headers));t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
        borders=OxmlElement('w:tblBorders')
        for edge in ['top','left','bottom','right','insideH','insideV']:
            e=OxmlElement('w:'+edge)
            for k,v in [('val','single'),('sz','4'),('color','D9D9D9')]:e.set(qn('w:'+k),v)
            borders.append(e)
        t._tbl.tblPr.append(borders)
        margins=OxmlElement('w:tblCellMar')
        for edge,val in [('top',36),('bottom',36),('left',65),('right',65)]:
            e=OxmlElement('w:'+edge);e.set(qn('w:w'),str(val));e.set(qn('w:type'),'dxa');margins.append(e)
        t._tbl.tblPr.append(margins)
        for col,width in zip(t.columns,widths):col.width=Inches(width)
        for j,label in enumerate(headers):t.rows[0].cells[j].text=label
        for values in rows:
            row=t.add_row()
            for j,value in enumerate(values):row.cells[j].text=str(value)
        for i,row in enumerate(t.rows):
            trpr=row._tr.get_or_add_trPr();trpr.append(OxmlElement('w:cantSplit'))
            if i==0:trpr.append(OxmlElement('w:tblHeader'))
            for j,cell in enumerate(row.cells):
                cell.width=Inches(widths[j]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                if i==0:
                    shading=OxmlElement('w:shd');shading.set(qn('w:fill'),'EDEDED');cell._tc.get_or_add_tcPr().append(shading)
                for p in cell.paragraphs:
                    p.alignment=WD_ALIGN_PARAGRAPH.LEFT if j in left_cols else WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_before=p.paragraph_format.space_after=Pt(0)
                    p.paragraph_format.line_spacing=1.03;p.paragraph_format.keep_with_next=False
                    for run in p.runs:self.font(run,size,i==0)
        return t

    def page(self):self.doc.add_page_break()

    def save(self,path):
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        p=self.doc.sections[0].footer.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');p._p.append(field)
        self.doc.core_properties.title='Checker review study results'
        self.doc.core_properties.author=''
        self.doc.save(path)


def make_report(d,r,path,figure,paragraphs):
    from docx.shared import Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    w=WordReport();a,b=r['overall']['Manual'],r['overall']['Tool-assisted']
    m,l=r['models']['seconds'],r['models']['log_seconds'];design=r['design'];config=r['study_config']
    w.para('Checker 对照研究结果','Title',after=8)
    w.para(f"工具辅助审核平均用时为 {number(b['mean_seconds']/60)} min，人工审核为 {number(a['mean_seconds']/60)} min；两种方法分别检出 {b['detected']}/{b['opportunities']} 和 {a['detected']}/{a['opportunities']} 次预设错误机会。调整病例和审核者后，工具辅助审核的平均用时差为 {number(m['difference_minutes'])} min（95% CI，{number(m['ci95_low_minutes'])} 至 {number(m['ci95_high_minutes'])}）。",after=7)
    src=r['source']
    w.note(f"数据来源为 {src['file_name']}，工作表“{src['sheet']}”，A{src['first_record_row']}:H{src['last_record_row']}；分析日期为 {r['analysis_date']}。原始耗时以秒计算，汇总表换算为分钟。")
    w.heading('研究设计与评价口径')
    lo=int(d.groupby('case').seeded.first().min());hi=int(d.groupby('case').seeded.first().max())
    w.para(f"{design['checkers']} 名审核者评估 {design['cases']} 个粒子治疗病例，病例各含 {lo}–{hi} 个预设技术或配置错误，共 {design['distinct_seeded_errors']} 个不同错误。每个病例由 {2*design['reviews_per_case_per_method']} 名不同审核者评估，两种方法各 {design['reviews_per_case_per_method']} 人；每名审核者在两种方法下的审核次数平衡，共 {design['reviews']} 次。同一审核者不以两种方法重复审核同一病例。",size=10.5)
    conditions=[]
    if config['review_method_and_order_randomized']:conditions.append('方法和顺序随机分配')
    if config['checkers_unaware_of_seeded_error_number_and_types']:conditions.append('审核者不预先获知错误数量和类型')
    if conditions:w.para('；'.join(conditions)+'。',size=10.5)
    timing='工具辅助审核计时'+('包含' if config['time_includes_script_and_manual_confirmation'] else '不包含')+'脚本运行和人工确认，'+('不包含' if config['time_excludes_error_correction'] else '包含')+'错误修改。'
    w.para(timing+f"每个错误在每种方法下评估 {design['reviews_per_case_per_method']} 次，因此每种方法各有 {a['opportunities']} 次检出机会。“完整检出审核”指发现该病例中的全部预设错误。",size=10.5)
    w.heading('总体结果')
    rows=[['审核次数',a['reviews'],b['reviews']]]
    rows += [['用时均值 ± SD（min）',*[f"{number(s['mean_seconds']/60)} ± {number(s['sd_seconds']/60)}" for s in [a,b]]],
             ['用时中位数（IQR，min）',*[f"{number(s['median_seconds']/60)} ({number(s['q25_seconds']/60)}–{number(s['q75_seconds']/60)})" for s in [a,b]]],
             ['用时范围（min）',*[f"{number(s['min_seconds']/60)}–{number(s['max_seconds']/60)}" for s in [a,b]]],
             ['预设错误检出机会',rate(a['detected'],a['opportunities']),rate(b['detected'],b['opportunities'])],
             ['漏检机会数',a['missed'],b['missed']],
             ['完整检出审核',rate(a['complete_reviews'],a['reviews']),rate(b['complete_reviews'],b['reviews'])]]
    w.table(['指标','人工审核','工具辅助审核'],rows,[3,2.05,2.05],left_cols=(0,))
    diff=r['descriptive_differences']
    w.note(f"总体算术平均用时减少 {number(diff['unadjusted_mean_time_reduction_percent'],1)}%；预设错误机会检出比例相差 {number(diff['detection_difference_percentage_points'],1)} 个百分点，完整检出审核比例相差 {number(diff['complete_review_difference_percentage_points'],1)} 个百分点。以上比例差为描述性结果。")
    w.heading('调整后的用时比较')
    w.table(['模型','工具辅助相对人工的估计','95% CI','双侧 p'],[
        ['原始用时线性模型',number(m['difference_minutes'])+' min',number(m['ci95_low_minutes'])+' 至 '+number(m['ci95_high_minutes']),p_text(m['p_two_sided']).removeprefix('p ')],
        ['对数用时敏感性分析','时间比 '+number(l['time_ratio']),number(l['ratio_ci95_low'])+'–'+number(l['ratio_ci95_high']),p_text(l['p_two_sided']).removeprefix('p ')]
    ],[2.05,2.30,1.70,1.05],9.5,left_cols=(0,))
    w.note(f"两模型均纳入审核方法、病例和审核者固定效应，使用 HC3 异方差稳健标准误和残差自由度 {int(m['df_residual'])} 进行推断（n = {m['n']}）。")
    w.page();w.heading('按审核者汇总的结果')
    lookup={(x['checker'],x['method']):x for x in r['checker_summary']};rows=[]
    for checker in sorted(d.checker.unique()):
        x,y=lookup[checker,'Manual'],lookup[checker,'Tool-assisted']
        rows.append([checker,x['reviews'],number(x['mean_seconds']/60),number(y['mean_seconds']/60),
                     number(100*(1-y['mean_seconds']/x['mean_seconds']),1)+'%',rate(x['detected'],x['opportunities']),rate(y['detected'],y['opportunities'])])
    w.table(['Checker','每种方法\n审核数','人工均值\n（min）','辅助均值\n（min）','均值减少','人工检出\n机会','辅助检出\n机会'],rows,[.92,.66,.85,.85,.76,1.53,1.53],9.5)
    w.note('各审核者在两种方法下评估的病例不同，表中均值减少仅作描述，不能据此评价个人能力或解释为病例内配对效应；检出比例的分母也可能不同。')
    w.heading('按病例汇总的结果')
    lookup={(x['case'],x['method']):x for x in r['case_summary']};rows=[]
    for case in sorted(d.case.unique()):
        x,y=lookup[case,'Manual'],lookup[case,'Tool-assisted']
        rows.append([case,x['site'],x['seeded_per_case'],number(x['mean_seconds']/60),number(y['mean_seconds']/60),rate(x['detected'],x['opportunities']),rate(y['detected'],y['opportunities'])])
    w.table(['病例','部位','预设\n错误数','人工均值\n（min）','辅助均值\n（min）','人工检出\n机会','辅助检出\n机会'],rows,[.49,.79,.60,.90,.90,1.71,1.71],9.5)
    w.note(f"每个病例、每种方法均有 {design['reviews_per_case_per_method']} 次审核，来自不同审核者。病例内检出机会数是该病例预设错误数与审核次数的乘积。")
    w.heading('漏检分布与解释范围')
    groups='；'.join(f'{item} {n} 次' for item,n in miss_groups(d)) or '无'
    w.para(f"人工审核漏检机会共 {a['missed']} 次，按原表漏检条目文本汇总为 {groups}。工具辅助审核漏检机会共 {b['missed']} 次。同一病例可被不同审核者分别漏检，按检出机会计数；逐次记录见明细。",size=10.5)
    w.para('检出机会是对同一批预设错误的重复观察，本报告不将每组的检出机会作为独立样本进行检出率假设检验。病例和审核者固定效应模型属于探索性分析，HC3 不等同于处理全部病例或审核者内相关性的聚类模型。结果适用于本次测试条件，不能直接推断常规临床审核的敏感度、特异度或假阳性负担；也未评价错误修改和重复审核的总工作量。',size=10.5)
    w.page();w.heading('可直接用于论文的英文结果')
    w.para('Review performance in the controlled study','Heading 2',after=5)
    for text in paragraphs:w.para(text,size=10.5)
    p=w.para(after=2,keep=True);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(figure),width=Inches(7.1))
    w.para('Figure 3. Review performance with manual and tool-assisted methods.','Caption',after=5)
    w.note('图 a 展示逐次审核用时，箱体为四分位范围，中线为中位数。图 b 按病例汇总不同审核者的检出结果，连线连接同一病例的两种方法汇总值，不代表同一审核者的配对记录。')
    w.page();w.heading('逐次审核明细')
    w.para('Supplementary Table S2. Individual review times and seeded-error detection results.',size=10,after=5,keep=True)
    rows=[[x.case,x.site,x.checker,x.method,format(x.seconds,'g'),x.seeded,x.detected,x.missed,x.missed_item] for x in d.itertuples()]
    w.table(['Case\nID','Site','Checker\nID','Review\nmethod','Review\ntime (s)','Seeded\nerrors (n)','Detected\nerrors (n)','Missed\nerrors (n)','Missed inspection\nitem(s)'],rows,[.43,.65,.75,.88,.63,.57,.60,.57,2.02],9,left_cols=(8,))
    w.note(f"Each row represents one review. The {design['distinct_seeded_errors']} distinct seeded errors were each assessed {design['reviews_per_case_per_method']} times per method, yielding {a['opportunities']} error-detection opportunities per method.")
    inclusion='included' if config['time_includes_script_and_manual_confirmation'] else 'excluded'
    correction='excluded' if config['time_excludes_error_correction'] else 'included'
    w.note(f'Tool-assisted review time {inclusion} script execution and manual confirmation. Time spent correcting identified errors was {correction}. None indicates that no seeded errors were missed.')
    w.save(path)
