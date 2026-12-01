"""Normalize public KB type records without mixing portal counts or prices."""
from decimal import Decimal,InvalidOperation
from urllib.parse import urlparse
import re

def number(value,integer=False):
 try:
  n=Decimal(str(value).replace(',',''))
  if not n.is_finite() or n<0:return None
  return int(n) if integer and n==n.to_integral_value() else None if integer else float(n)
 except (ValueError,TypeError,InvalidOperation):return None

def type_records(row):
 records=[]
 for t in row.get('types',[]):
  area=number(t.get('전용면적'))
  if str(t.get('단지기본일련번호'))!=str(row['id']) or not area or t.get('사용여부')!='1':continue
  gallery=t.get('평면도보기주소') or ''
  if urlparse(gallery).hostname!='land.naver.com':gallery=None
  records.append({'provider':'KB부동산','providerComplexId':str(row['id']),'providerComplexName':row['name'],'id':str(t.get('면적일련번호')),'exclusiveArea':area,'supplyArea':number(t.get('공급면적')),'contractArea':number(t.get('계약면적')),'typeLabel':str(t.get('주택형타입내용') or ''),'households':number(t.get('세대수'),True),'rooms':number(t.get('방수'),True),'bathrooms':number(t.get('욕실수'),True),'saleRegistrationCount':number(t.get('매매건수'),True),'leaseRegistrationCount':number(t.get('전세건수'),True),'rentRegistrationCount':number(t.get('월세건수'),True),'naverComplexId':number(t.get('네이버단지코드'),True),'galleryUrl':gallery,'sourceUrl':row['sourceUrl'],'checkedAt':row['checkedAt']})
 return records

def public_plans(row):
 """Only source-published image paths on the public file host, never admin URLs."""
 plans=[]
 for t in row.get('types',[]):
  area=number(t.get('전용면적'))
  if str(t.get('단지기본일련번호'))!=str(row['id']) or not area or t.get('사용여부')!='1' or t.get('평면도노출여부')!='1':continue
  if t.get('이미지도메인URL')!='https://file.kbland.kr/image':continue
  for variant,pathkey,filekey in [('기본','기본컨텐츠경로','기본평면도이미지파일명'),('확장','확장컨텐츠경로','확장형평면도이미지파일명')]:
   path=t.get(pathkey) or '';name=t.get(filekey) or ''
   if not path.startswith('/kbstar/land/img/') or '..' in path or not re.fullmatch(r'[A-Za-z0-9_.-]+\.(?:jpg|png)',name):continue
   plans.append({'url':t['이미지도메인URL']+'/'+path.strip('/')+'/'+name,'provider':'KB부동산','exclusiveArea':area,'supplyArea':number(t.get('공급면적')),'typeLabel':str(t.get('주택형타입내용') or t.get('KMS평형코드') or ''),'variant':variant,'rooms':number(t.get('방수'),True),'bathrooms':number(t.get('욕실수'),True),'households':number(t.get('세대수'),True),'sourceUrl':row['sourceUrl'],'typeMatch':'exact-source-type-area','rights':'KB부동산 공개 타입 자료의 이미지 직접 연결 · 원문 이용조건 확인'})
 return plans
