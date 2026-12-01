"""Read the data-only literal subset of a public TanStack/Seroval SSR stream.

This is a parser, never JavaScript execution. Calls, constructors, property access
and arbitrary expressions are rejected. Only Relay records are returned.
"""
import json,re
class LiteralReader:
 def __init__(self,text):
  self.text=text;self.assignments={int(m[1]):m.end() for m in re.finditer(r'\$R\[(\d+)\]\s*=',text)};self.cache={};self.ends={};self.active=set();self.steps=0
 def reference(self,key,depth):
  if key in self.cache:return self.cache[key]
  if key in self.active:return None
  if key not in self.assignments:raise ValueError('Unknown reference')
  self.active.add(key)
  try:value,end=self.value(self.assignments[key],depth+1);self.cache[key]=value;self.ends[key]=end;return value
  finally:self.active.remove(key)
 def value(self,i,depth=0):
  self.steps+=1
  if depth>100 or self.steps>500000:raise ValueError('Literal size bound')
  t=self.text;n=len(t)
  while i<n and t[i].isspace():i+=1
  if i>=n:raise ValueError('End of input')
  if t[i]=='"':return json.JSONDecoder().raw_decode(t,i)
  if t[i]=='{':
   obj={};i+=1
   while True:
    while i<n and t[i].isspace():i+=1
    if t[i]=='}':return obj,i+1
    if t[i]=='"':key,i=json.JSONDecoder().raw_decode(t,i)
    else:
     m=re.match(r'[A-Za-z_$][\w$]*',t[i:])
     if not m:raise ValueError('Expected literal key')
     key=m[0];i+=len(m[0])
    while t[i].isspace():i+=1
    if t[i]!=':':raise ValueError('Expected colon')
    value,i=self.value(i+1,depth+1);obj[key]=value
    while t[i].isspace():i+=1
    if t[i]=='}':return obj,i+1
    if t[i]!=',':raise ValueError('Expected comma')
    i+=1
  if t[i]=='[':
   array=[];i+=1
   while True:
    while t[i].isspace():i+=1
    if t[i]==']':return array,i+1
    value,i=self.value(i,depth+1);array.append(value)
    while t[i].isspace():i+=1
    if t[i]==']':return array,i+1
    if t[i]!=',':raise ValueError('Expected array comma')
    i+=1
  ref=re.match(r'\$R\[(\d+)\](\s*=)?',t[i:])
  if ref:
   key=int(ref[1]);end=i+len(ref[0]);value=self.reference(key,depth)
   if ref[2]:end=self.ends[key]
   return value,end
  for literal,value in [('null',None),('true',True),('false',False),('undefined',None),('void 0',None),('!0',True),('!1',False)]:
   if t.startswith(literal,i):return value,i+len(literal)
  m=re.match(r'-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?',t[i:])
  if m:return json.loads(m[0]),i+len(m[0])
  raise ValueError('Non-data expression rejected')

def relay_records(html):
 records={}
 for match in re.finditer(r'<script\b[^>]*id=["\']\$tsr-stream-barrier["\'][^>]*>([\s\S]*?)</script>',html):
  text=match[1]
  if len(text)>40*1024*1024:continue
  reader=LiteralReader(text)
  for m in re.finditer(r'\$R\[(\d+)\]\s*=\s*\{__id:',text):
   try:
    value=reader.reference(int(m[1]),0)
    if isinstance(value,dict) and isinstance(value.get('__id'),str) and value.get('__typename'):records[value['__id']]=value
   except (ValueError,IndexError,RecursionError):continue
 return records
