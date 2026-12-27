"""在空白画布上绘制六幅插图。图 1 至图 3 为说明规则的构造示例。"""
from 复算 import *
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
import os
folder=here/'插图'
folder.mkdir(exist_ok=True)
fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
@lru_cache(None)
def font(size,style='n'):
    return ImageFont.truetype(str(fonts/{'n':'msyh.ttc','b':'msyhbd.ttc'}[style]),size)
ink='#183751'
blue='#235D94'
teal='#007B76'
red='#B6451C'
gray='#526775'
grid='#C4D2DB'
lt='#E8F5F2'
lr='#FBEDE6'
lb='#EAF1F8'
white='white'
def canvas(y,x=1500):
    global im,d
    im=Image.new('RGB',(x,y),'white')
    d=ImageDraw.Draw(im)
def tx(x,y,v,size=35,c=ink,style='n',align='center'):
    t=str(v)
    f=font(size,style)
    l,u,r,b=d.textbbox((0,0),t,font=f)
    dx={'left':l,'center':(l+r)/2,'right':r}[align]
    d.text((int(x-dx),int(y-(u+b)/2)),t,font=f,fill=c)
def line(x,y,X,Y,c=grid,w=3):d.line((x,y,X,Y),c,w)
def dot(x,y,c,r=10,shape=0):
    if shape==0:d.ellipse((x-r,y-r,x+r,y+r),c)
    elif shape==1:d.rectangle((x-r,y-r,x+r,y+r),fill=white,outline=c,width=5)
    else:d.polygon([(x-r-2,y+r),(x,y-r-2),(x+r+2,y+r)],c)
def save(name):im.save(folder/(name+'.png'),dpi=(300,300))

canvas(340)
for y,t in [(53,'时隙'),(148,'槽末 AoII'),(249,'是否超限')]:tx(110,y,t,36,ink,'b')
for i in range(1,9):
    x=170+i*155
    c=red if i==7 else teal if i==8 else ink
    d.rectangle((x-72,103,x+72,195),fill=lr if i==7 else lt if i==8 else lb)
    tx(x,53,i,38);tx(x,149,i-1 if i<8 else 0,42,c,'b')
    tx(x,248,'是' if i==7 else '否',35,c,'b' if i==7 else 'n')
line(243,285,1484,285)
tx(325,313,'触发报警',32,blue,'b')
tx(1410,313,'收到确认',32,teal,'b')
save('图1_错误信息年龄')

canvas(508)
for x,t in [(125,'阶段'),(694,'候选编号与实际发送者'),(1301,'公共反馈')]:tx(x,32,t,37,ink,'b')
for j,(label,eligible,real,result) in enumerate([
    ('首次发送',range(1,9),[3,4,7],'失败'),
    ('二分 1',range(1,5),[3,4],'失败'),
    ('二分 2',[1,2],[],'空闲'),
    ('二分 3',[3],[3],'确认 3 号'),
    ('退出检查',[4,7],[4,7],'失败')]):
    y=102+70*j
    tx(125,y,label)
    for i in range(1,9):
        x=212+108*i
        d.rectangle((x-49,y-30,x+49,y+30),fill=(teal if result.startswith('确认') else red) if i in real else '#C8E0F2' if i in eligible else '#F4F5F6')
        tx(x,y,i,37,white if i in real else ink if i in eligible else '#728595','b' if i in real else 'n')
    tx(1301,y,result,36,red if result=='失败' else teal if real else gray,'b')
line(18,425,1480,425)
for x,t,c in [(100,'未参与', '#F4F5F6'),(398,'候选区内无报警','#C8E0F2'),(930,'发送失败',red),(1250,'发送成功',teal)]:
    d.rectangle((x-38,450,x-7,481),fill=c,outline=grid)
    tx(x+7,466,t,34,ink,'n','left')
save('图2_二分重传')

canvas(438)
for x,t in [(145,'发送组'),(145,'')]:
    if t:tx(x,38,t,37,ink,'b')
for j,t in enumerate(['A','B','C','D','E']):
    x=392+240*j
    tx(x,38,t,39,ink,'b')
    for k,i in enumerate([[1,6,9,12],[3,4,13,14],[2,7,15,19],[5,8,10,16],[11,17,18,20]][j]):
        y=108+k*55
        selected=i in (1,3,6,15)
        d.rectangle((x-93,y-25,x+93,y+25),fill=(red if j==0 else teal) if selected else lb)
        tx(x,y,i,34,white if selected else ink,'b' if selected else 'n')
    tx(x,344,['失败','确认 3 号','确认 15 号','空闲','空闲'][j],34,[red,teal,teal,gray,gray][j],'b')
line(24,308,1470,308)
tx(145,187,'节点编号',36,ink,'b')
tx(145,344,'扫描反馈',36,ink,'b')
line(24,382,1470,382)
tx(750,414,'深色标出扫描开始时的待报成员。橙色表示本次发送失败，绿色表示成功。',32,ink)
save('图3_分组扫描')

canvas(584)
for j,(m,label,c) in enumerate([('old','旧规则',blue),('pool16','累计 16 轮',teal),('round_robin','固定轮询',red)]):
    x=465+j*336
    d.rectangle((x-39,18,x-6,50),fill=c);tx(x+15,34,label,35,ink,'n','left')
tx(10,37,'V(5)（%）',36,ink,'b','left')
for i in range(0,10,2):
    y=483-44*i
    line(100,y,1480,y,grid if i else gray,2)
    tx(71,y,i,34,gray,'n','right')
for k,t in enumerate(['前段  ρ = 0.50','中段  ρ = 0.80','后段  ρ = 0.50']):
    x=330+456*k
    tx(x,547,t,36,ink,'b')
    for j,(m,c) in enumerate([('old',blue),('pool16',teal),('round_robin',red)]):
        a=x+(j-1)*121
        v=mean(series('main',m,'over5',k+1))
        y=483-44*v
        d.rectangle((a-45,y,a+45,481),fill=c)
        tx(a,y-31,f'{v:.2f}',34,c,'b')
save('图4_变载分段')

canvas(672)
loads=[k/50 for k in range(1,31)]
for side,(L,R,top,bottom,ticks,title) in enumerate([(90,701,30,0,range(0,31,5),'（a）超限占比 V(5)（%）'),(871,1450,1.1,-.65,[-.5,0,.5,1],'（b）BI 减 HYBRID（百分点）')]):
    tx((L+R)/2,35,title,37,ink,'b')
    X=lambda r:L+r/.6*(R-L)
    Y=lambda v:537-(v-bottom)/(top-bottom)*392
    for k in ticks:
        y=Y(k)
        line(L,y,R,y,grid if k else gray,2 if k else 4)
        tx(L-18,y,f'{k:g}'.replace('-','−'),32,gray,'n','right')
    for k in range(7):
        x=X(k/10)
        line(x,537,x,548,gray)
        tx(x,579,f'{k/10:.1f}',32,gray)
    line(L,145,L,537,gray);line(L,537,R,537,gray)
    tx((L+R)/2,632,'全网负载 ρ（次 / 时隙）',34)
    if not side:
        for j,(m,t,c) in enumerate([('DELTA','DELTA-fixed',gray),('BI','BI',blue),('HYBRID','HYBRID',teal)]):
            x=[76,385,530][j]
            line(x,101,x+53,101,c,5);dot(x+27,101,c,10,j)
            tx(x+66,101,t,32,c,'b','left')
            pts=[(X(r),Y(avg('region',r,m))) for r in loads]
            d.line(pts,c,6,joint='curve')
            for x,y in pts[(j*2)%5::5]:dot(x,y,c,10,j)
    else:
        tx((L+R)/2,91,'正值表示 HYBRID 超限更少',33,teal,'b')
        pts=[(X(r),Y(gains(r)[0])) for r in loads]
        d.line(pts,ink,5,joint='curve')
        for r,(x,y) in zip(loads,pts):dot(x,y,teal if gains(r)[0]>0 else red,8,0 if gains(r)[0]>0 else 2)
        v=gains(.30)[0]
        line(X(.30)-26,Y(v)-37,X(.30),Y(v),teal,3)
        tx(X(.30)-33,Y(v)-46,f'ρ=0.30，{v:.3f}',32,teal,'b','right')
        v=gains(.6)[0]
        line(X(.6)-98,Y(v)-33,X(.6),Y(v),red,3)
        tx(X(.6)-111,Y(v)-37,f'{v:.3f}'.replace('-','−'),34,red,'b','right')
save('图5_负载与改善量')

canvas(682)
tx(15,37,'负载 ρ',34,ink,'b','left')
tx(715,38,'BI 减 HYBRID（百分点）',36,ink,'b')
tx(1345,38,'HYBRID 胜出',33,ink,'b')
X=lambda v:142+(v+1.2)/2.6*1054
for t in [-1,-.5,0,.5,1]:
    x=X(t)
    line(x,83,x,568,gray if t==0 else grid,4 if t==0 else 2)
    tx(x,599,f'{t:g}'.replace('-','−'),33,gray)
for j,r in enumerate([.30,.52,.54,.60]):
    y=139+122*j
    tx(83,y,f'{r:.2f}',36,ink,'b')
    ds=sorted(x-y for x,y in zip(vec('region',r,'BI'),vec('region',r,'HYBRID')))
    taken=[]
    for v in ds:
        x=X(v)
        for a in [0,-1,1,-2,2,-3,3]:
            h=y+a*21
            if all((x-b)**2+(h-z)**2>=399 for b,z in taken):break
        taken.append((x,h));dot(x,h,teal if v>0 else red,9,0 if v>0 else 1)
    tx(1345,y,f'{sum(v>0 for v in ds)} / {len(ds)}',38,ink,'b')
    if j!=3:line(6,y+61,1472,y+61,grid,2)
dot(X(-.64)-100,650,red,10,1)
tx(X(-.64),650,'BI 更低',35,red,'b')
dot(X(.7)-147,650,teal,10,0)
tx(X(.7),650,'HYBRID 更低',35,teal,'b')
save('图6_各种子配对差')
