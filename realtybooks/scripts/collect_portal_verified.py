"""Collect only URL-owned public SSR/JSON-LD property facts."""
import collect_bundang as collector
from portal_parser import parse_property_page

def complex_page(html,url):
 d=parse_property_page(html,url);address=d.get('address') or '';coords=d.get('coordinates')
 in_bounds=bool(coords and 127.0<coords[0]<127.21 and 37.3<coords[1]<37.48)
 if d.get('legalDong') not in collector.DONGS or ('분당' not in address and not in_bounds):return None
 if d.get('housingType') in ['오피스텔','연립','빌라']:return None
 d['collectedAt']=collector.NOW
 return d

def article_page(html,url):
 d=parse_property_page(html,url)
 d.update(checkedAt=collector.NOW,provider='당근부동산',status='공개 매물 원문 관측 · 현재 판매 가능 여부 재확인 필요',coverage='단지 원문에 연결된 개별 표본 · 전체 포털 전수 아님')
 return d

collector.parse_complex=complex_page
collector.parse_article=article_page
collector.run_stage('portal',collector.collect_portal)
