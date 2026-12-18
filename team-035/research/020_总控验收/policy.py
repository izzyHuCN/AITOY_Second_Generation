from gate import *
def data():
 ac={(x['arm'],x['pcm']):x for x in read(q/'acoustic.csv')}
 assert len(ac)==4416
 for name in dict.fromkeys(x[0] for x in ac):
  src=c/(name+'.csv')
  rows=read(src if src.exists() else r/('w19b_'+name[:5]+'.csv'))
  for x in rows:
   z=ac[name,x['pcm_sha256']]
   x['regret']=float(z['regret']);x['greedy']=z['greedy']
   x['features']=features(x)
   x['base_gate']=x['decision']=='accept' and float(x['margin'])>=.5
  yield name,rows
if __name__=='__main__':
 for name,a in data():
  print(name,evaluate(a,lambda x:x['base_gate']),*[evaluate(a,lambda x:x['features'][2]>=.5 and x['regret']<=j) for j in [1,1.5,2,2.5,3,4]])
  if name.startswith('p') and '400' in name:
   print([(x['id'],round(x['regret'],2),round(float(x['margin']),2),round(float(x['spf']),2),x['greedy']) for x in a if x['base_gate'] and x['equiv']=='0'])
