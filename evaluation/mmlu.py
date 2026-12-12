"""Score archived TurkishMMLU predictions or evaluate a local merged checkpoint. No remote model code."""
from protokol import P, sha, score, prompt, options, lines, dump, letters, json
import argparse

def main():
 ap=argparse.ArgumentParser();ap.add_argument('folder',type=P,help='root of TurkishMMLU snapshot');ap.add_argument('predictions',type=P);ap.add_argument('--model',help='optional local HF model directory, requires GPU');args=ap.parse_args()
 rev,files=json.loads(P(__file__).with_name('manifest.json').read_text());data=[]
 for name,count,digest in files:
  f=args.folder/name
  if sha(f)!=digest:raise ValueError(name)
  part=json.loads(f.read_text());assert len(part)==count
  data.extend(dict(r,id=f.stem+':'+str(i)) for i,r in enumerate(part))
 assert len(data)==900
 if args.model:
  if args.predictions.exists():raise FileExistsError(args.predictions)
  import torch
  from transformers import AutoTokenizer,AutoModelForCausalLM
  tok=AutoTokenizer.from_pretrained(args.model,local_files_only=True);enc=lambda s:tok.encode(s,add_special_tokens=False);ids=options(enc)
  model=AutoModelForCausalLM.from_pretrained(args.model,dtype=torch.bfloat16,device_map={'':0},local_files_only=True).eval();pred=[]
  with torch.inference_mode():
   for row in data:
    text=prompt(row);x=enc(text);assert all(enc(text+k)==x+[n] for k,n in zip(letters,ids))
    v=model(input_ids=torch.tensor([x],device=model.device),logits_to_keep=1,use_cache=False).logits[0,-1,ids].float().tolist()
    pred.append(dict(id=row['id'],text=letters[v.index(max(v))],logits=v))
  dump(args.predictions,pred)
 results=lines(args.predictions);print(rev,score(data,results),'/',len(data),'top ties',sum(z['logits'].count(max(z['logits']))>1 for z in results))
if __name__=='__main__':main()
