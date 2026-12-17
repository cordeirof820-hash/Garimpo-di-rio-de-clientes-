import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, white
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit
S=sys.argv[1]; out=sys.argv[2]
G=HexColor('#A8843F'); TX=HexColor('#3a3a3a'); GR=HexColor('#777777'); BG=HexColor('#f8f3e8')
W,H=A4; L=20*mm; R=W-20*mm
c=canvas.Canvas(out,pagesize=A4); c.setTitle('Pesquisa rápida - Fernanda Cordeiro Advocacia')
f=c.acroForm
lw,lh=553,355  # logo_crop size ratio
h=26*mm; w=h*lw/lh
c.drawImage(f'{S}/logo_crop.png',(W-w)/2,H-14*mm-h,w,h,mask='auto')
y=H-14*mm-h-12*mm
c.setFillColor(G); c.setFont('Times-Roman',22); c.drawCentredString(W/2,y,'Pesquisa rápida')
y-=6*mm; c.setFillColor(GR); c.setFont('Times-Roman',11); c.drawCentredString(W/2,y,'Leva 1 minuto')
def para(t,y,font='Times-Roman',size=11.5,col=TX,x=L,width=None,lead=1.45):
    c.setFont(font,size); c.setFillColor(col)
    for ln in simpleSplit(t,font,size,width or (R-x)):
        c.drawString(x,y,ln); y-=size*lead
    return y
y-=11*mm
y=para('Obrigada por confiar no escritório! Muitos dos nossos clientes chegam por indicação de quem já foi atendido por nós, e eu quero agradecer de um jeito que faça sentido para você.',y)
# nome
y-=5*mm
c.setFont('Times-Bold',11.5); c.setFillColor(TX); c.drawString(L,y,'Seu nome:')
f.textfield(name='nome',x=L+20*mm,y=y-2.5*mm,width=R-L-20*mm,height=7.5*mm,borderColor=G,fillColor=white,borderWidth=0.8,fontSize=11,fontName='Times-Roman',tooltip='Seu nome')
y-=13*mm
y=para('1. Se você indicasse alguém e essa pessoa contratasse assessoria em leilão, usucapião, inventário ou distrato imobiliário (rescisão de contrato de imóvel adquirido na planta), o que você gostaria de ganhar?',y,'Times-Bold',12.5,G)
y=para('Válido para indicações que contratarem um desses quatro serviços. A recompensa é entregue depois que o escritório receber os honorários do indicado; nos casos com honorários de êxito, só após o êxito e o recebimento.',y+1*mm,'Times-Italic',10.5,GR)
y-=2*mm
ops=[('hotel','Um fim de semana em hotel próximo de Curitiba, com pensão completa, para você e um acompanhante'),
     ('dinheiro','R$ 1.500 em dinheiro'),
     ('credito','Crédito de R$ 2.500 de desconto em honorários, para usar em qualquer serviço do escritório (para você ou um familiar)'),
     ('outro','Outro. Qual?')]
for v,t in ops:
    f.radio(name='premio',value=v,selected=False,x=L,y=y-2*mm,size=6*mm,buttonStyle='circle',shape='circle',borderColor=G,fillColor=white,textColor=G,borderWidth=1,tooltip=t)
    if v=='outro':
        c.setFont('Times-Roman',11.5); c.setFillColor(TX); c.drawString(L+10*mm,y,t)
        y-=4*mm
        f.textfield(name='outro_qual',x=L+10*mm,y=y-16*mm,width=R-L-10*mm,height=16*mm,borderColor=G,fillColor=white,borderWidth=0.8,fontSize=11,fontName='Times-Roman',fieldFlags='multiline',tooltip='Escreva aqui o que você gostaria de ganhar')
        y-=22*mm
    else:
        y=para(t,y,x=L+10*mm)-3.5*mm
y-=3*mm
y=para('2. Hoje você conhece alguém que precise de ajuda com leilão de imóvel, usucapião, inventário, distrato de imóvel na planta ou isenção de IR por doença grave?',y,'Times-Bold',12.5,G)
y-=2*mm; x=L
for v,t in [('sim','Sim'),('talvez','Talvez'),('nao','Não no momento')]:
    f.radio(name='conhece',value=v,selected=False,x=x,y=y-2*mm,size=6*mm,buttonStyle='circle',shape='circle',borderColor=G,fillColor=white,textColor=G,borderWidth=1,tooltip=t)
    c.setFont('Times-Roman',11.5); c.setFillColor(TX); c.drawString(x+8*mm,y,t); x+=8*mm+c.stringWidth(t,'Times-Roman',11.5)+12*mm
y-=12*mm
c.setFont('Times-Bold',11.5); c.setFillColor(TX); c.drawString(L,y,'Se sim ou talvez, quem? (opcional)')
f.textfield(name='indicado',x=L,y=y-10*mm,width=R-L,height=7.5*mm,borderColor=G,fillColor=white,borderWidth=0.8,fontSize=11,fontName='Times-Roman',tooltip='Nome e telefone de quem você indicaria')
y-=19*mm
txt='Como responder: Preencha os campos neste próprio PDF, salve e me devolva pelo WhatsApp. Se preferir, é só me responder por mensagem com o número da opção (ex.: "1 e talvez").'
lines=simpleSplit(txt,'Times-Roman',11,R-L-12*mm); bh=len(lines)*11*1.45+8*mm
c.setFillColor(BG); c.rect(L,y-bh+5*mm,R-L,bh,stroke=0,fill=1); c.setFillColor(G); c.rect(L,y-bh+5*mm,1,bh,stroke=0,fill=1)
para(txt,y-1*mm,size=11,x=L+6*mm,width=R-L-12*mm)
# rodapé
c.setStrokeColor(HexColor('#e3d6b8')); c.setLineWidth(0.6); c.line(L,34*mm,R,34*mm)
c.drawImage(f'{S}/rodape.png',L-2*mm,10*mm,22*mm*393/171,22*mm,mask='auto')
c.setFont('Times-Roman',8.5); c.setFillColor(HexColor('#999999'))
for i,ln in enumerate(simpleSplit('Suas respostas são usadas só para organização interna do escritório, conforme a LGPD.','Times-Roman',8.5,80*mm)):
    c.drawString(R-80*mm,20*mm-i*11,ln)
c.save()
