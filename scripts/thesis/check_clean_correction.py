import os
os.environ.setdefault("RAG_PROFILE", "paper")  # ponašanje iz rada (vidi settings.py)
import sys, json; sys.path.insert(0,'.')
import numpy as np
from scipy import stats
from run_experiments import RAGEngine, rank_metrics, question_text, load_questions
qs=[q for q in load_questions('data/eval_questions.json',None) if q['answerable']]
e=RAGEngine(rag_type='naive',alpha=0.5)
for rt in ['naive','parent']:
  res={}
  for corr in (True,False):
    e.rag_type=rt; e.alpha=0.5; e.use_query_correction=corr
    rr=[];h5=[]
    for q in qs:
        r,_,_=e.correct_and_retrieve(question_text(q,'bs')); m=rank_metrics(r,q); rr.append(m['reciprocal_rank']); h5.append(m['hit_at_5'])
    res[corr]=(np.array(rr),np.array(h5))
    print(rt,'correction',corr,'MRR',round(np.mean(rr),3),'Hit@5',round(np.mean(h5),3))
  print(rt,'wilcoxon p',stats.wilcoxon(res[True][0],res[False][0]).pvalue if (res[True][0]!=res[False][0]).any() else 1)
