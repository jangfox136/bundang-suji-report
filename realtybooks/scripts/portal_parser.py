"""Parse public property-page documents without network calls or private APIs.

Only the entity identified by the page URL may supply prices or coordinates.
Public review links contribute anonymous topic counts, never author identities
or copied comment bodies. Monetary units are explicit in the returned fields.
"""
from __future__ import annotations

import base64
from decimal import Decimal, InvalidOperation
from html import unescape
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlparse

MAX_STORE_BYTES = 40 * 1024 * 1024
VOID = {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
BLOCKED = {'script','style','noscript','header','footer','nav'}
TOPICS = {
    '교통':['교통','역세권','지하철','출퇴근','버스','횡단보도'],
    '주차':['주차','이중주차'],
    '관리·노후':['관리','누수','배관','엘리베이터','노후','구축'],
    '생활·상권':['상권','마트','편의','병원'],
    '녹지·환경':['공원','탄천','산책','조경'],
    '교육':['학교','학군','통학'],
    '소음':['소음','층간','시끄','방음'],
}


class Element:
    def __init__(self, tag='', attrs=(), parent=None):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.content = []

    def descendants(self):
        for part in self.content:
            if isinstance(part, Element):
                yield part
                yield from part.descendants()

    def text(self, public=False):
        if public and self.tag in BLOCKED:
            return ''
        return ' '.join(part.text(public) if isinstance(part,Element) else part for part in self.content).strip()


class Document(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = self.current = Element()
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        element = Element(tag, attrs, self.current)
        self.current.content.append(element)
        if tag not in VOID:
            self.current = element

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        element = self.current
        while element.parent and element.tag != tag:
            element = element.parent
        if element.parent:
            self.current = element.parent

    def handle_data(self, text):
        self.current.content.append(text)


def parse_relay(html: str) -> dict:
    """Read an embedded JSON object or JSON-string assignment, without eval.

    The public SSR contract is window.RELAY_STORE. An absent or malformed store
    yields an empty object; caller can still use explicitly scoped JSON-LD/HTML.
    """
    match = re.search(r'window\s*\.\s*RELAY_STORE\s*=', html)
    if not match:
        from public_stream import relay_records
        return relay_records(html)
    source = html[match.end():].lstrip()
    if source.startswith('JSON.parse('):
        source = source[len('JSON.parse('):].lstrip()
    try:
        value, used = json.JSONDecoder().raw_decode(source)
        if used > MAX_STORE_BYTES:
            return {}
        for _ in range(2):
            if not isinstance(value,str):
                break
            if len(value.encode('utf-8')) > MAX_STORE_BYTES:
                return {}
            value = json.loads(value)
        if not isinstance(value,dict):
            return {}
        records = value.get('records')
        return records if isinstance(records,dict) else value
    except (ValueError, TypeError, RecursionError):
        return {}


def _number(value):
    if value is None or isinstance(value,bool):
        return None
    try:
        result = Decimal(str(value).replace(',','').strip())
        return float(result) if result.is_finite() else None
    except InvalidOperation:
        return None


def _integer(value):
    result = _number(value)
    return int(result) if result is not None and result.is_integer() else None


def _references(store, value):
    if isinstance(value,dict):
        if '__ref' in value:
            return [store.get(value['__ref'])]
        if '__refs' in value:
            return [store.get(key) for key in value['__refs']]
        return [value]
    if isinstance(value,list):
        return [node for part in value for node in _references(store,part)]
    return []


def _same_id(value, target):
    if value is None:
        return False
    text = str(value)
    if text == target or re.search(r'(?:^|[:/])'+re.escape(target)+r'$', text):
        return True
    if len(text)<240 and re.fullmatch(r'[A-Za-z0-9+/=_-]+',text):
        try:
            decoded = base64.b64decode(text + '='*(-len(text)%4)).decode('utf-8')
            return bool(re.search(r'(?:^|[:/])'+re.escape(target)+r'$',decoded))
        except (ValueError,UnicodeDecodeError):
            pass
    return False


def _target_record(store, kind, target):
    wanted = 'article' if kind=='article' else 'complex'
    candidates = []
    for key, record in store.items():
        if not isinstance(record,dict):
            continue
        type_name = str(record.get('__typename','')).lower()
        if wanted not in type_name or any(word in type_name for word in ('feed','review','photo','edge','connection')):
            continue
        explicit = any(_same_id(record.get(k),target) for k in ('originalId','complexId','id','__id'))
        explicit = explicit or _same_id(key,target)
        if explicit:
            candidates.append((3 if type_name==wanted else 2,record))
    if candidates:
        return max(candidates,key=lambda pair:pair[0])[1]
    # A root query reference containing the requested ID is also unambiguous.
    root = store.get('client:root',{})
    if isinstance(root,dict):
        for key, ref in root.items():
            if wanted in key.lower() and re.search(r'(?<!\d)'+re.escape(target)+r'(?!\d)',key):
                for record in _references(store,ref):
                    if isinstance(record,dict) and wanted in str(record.get('__typename','')).lower():
                        return record
    return None


def _nodes(value):
    if isinstance(value,list):
        for part in value:
            yield from _nodes(part)
    elif isinstance(value,dict):
        yield value
        for key in ('@graph','mainEntity','itemListElement','item'):
            if key in value:
                yield from _nodes(value[key])


def _json_ld(document):
    result=[]
    for element in document.root.descendants():
        if element.tag=='script' and element.attrs.get('type','').lower()=='application/ld+json':
            try:
                result.extend(_nodes(json.loads(element.text())))
            except (ValueError,TypeError):
                pass
    return result


def _ld_target(nodes, kind, target, title, url):
    wanted={'product','apartment','apartmentcomplex','residence','singlefamilyresidence','accommodation','realestatelisting'}
    ranked=[]
    for node in nodes:
        types=node.get('@type',[])
        if isinstance(types,str):types=[types]
        if not wanted.intersection(str(t).lower() for t in types):continue
        identifiers=[node.get('@id'),node.get('url'),node.get('productID'),node.get('sku')]
        matches_url=any(isinstance(v,str) and (v.split('#')[0].rstrip('/')==url.rstrip('/') or _same_id(v,target)) for v in identifiers)
        matches_title=bool(title and str(node.get('name','')).strip()==title.strip())
        if matches_url or matches_title:
            ranked.append((3 if matches_url else 1,node))
    return max(ranked,key=lambda pair:pair[0])[1] if ranked else None


def _address(value):
    if isinstance(value,str):return value.strip() or None
    if isinstance(value,dict):
        return ' '.join(str(value[k]).strip() for k in ('addressRegion','addressLocality','streetAddress') if value.get(k)) or None
    return None


def _coordinate(value):
    if not isinstance(value,dict):return None
    lat=_number(value.get('latitude',value.get('lat')))
    lon=_number(value.get('longitude',value.get('lng',value.get('lon'))))
    if lat is not None and lon is not None and -90<=lat<=90 and -180<=lon<=180:
        return [lon,lat]
    return None


def _money(text):
    """Parse only an explicitly 매매-labelled property heading, in 만원."""
    match=re.search(r'매매\s*((?:\d[\d,]*\s*억)?\s*(?:[\d,]+\s*(?:천|백|십)?\s*만)?(?:\s*원)?)',text)
    if not match or not match[1].strip():return None
    value=match[1]
    eok=re.search(r'([\d,]+)\s*억',value)
    man=re.search(r'([\d,]+)\s*(천|백|십)?\s*만',value)
    total=(int(eok[1].replace(',',''))*10000 if eok else 0)
    if man:total+=int(man[1].replace(',',''))*({'천':1000,'백':100,'십':10}.get(man[2],1))
    return total if total>0 else None


def _positive_integer(record, names):
    for name in names:
        value=_integer(record.get(name))
        if value is not None and value>=0:return value
    return None


def _primary_body(document):
    # Keep the first page entity's visible text. Related listings occur later.
    elements=list(document.root.descendants())
    h1=next((x for x in elements if x.tag=='h1'),None)
    if not h1:return None,[]
    start=elements.index(h1)
    stop=len(elements)
    for i in range(start+1,len(elements)):
        element=elements[i]
        if element.tag in ('h1','h2','h3') and re.search(r'비슷한 조건|근처 단지|인근 단지|추천 매물|매물 더보기',element.text(public=True)):
            stop=i;break
    return h1,elements[start:stop]


def parse_property_page(html: str, url: str) -> dict:
    """Extract whitelisted property fields from a public complex/article page.

    Return fields align with the collector's root-level metadata/listing model.
    Missing values remain None. No nearby entity can supply a missing price,
    coordinate, or floor. Source image URLs are links, not reuse permissions.
    """
    target_match=re.search(r'/(complexes|articles)/(\d+)(?:[/?#]|$)',url)
    if not target_match:
        raise ValueError('Expected a public /complexes/ID or /articles/ID page URL')
    kind='complex' if target_match[1]=='complexes' else 'article'
    target=target_match[2]
    source_url=url.split('#')[0]
    document=Document(html)
    h1,body=_primary_body(document)
    title=h1.text(public=True) if h1 else None
    body_text=' '.join(x.text(public=True) for x in body if x.tag in ('h1','h2','h3','p','dt','dd','td','th','span','li'))
    store=parse_relay(html)
    entity=_target_record(store,kind,target)
    ld_nodes=_json_ld(document)
    ld=_ld_target(ld_nodes,kind,target,title,source_url)
    result={'kind':kind,'id':target,'sourceUrl':source_url,'title':title,'name':None,
            'address':None,'legalDong':None,'housingType':None,'households':None,'approvalDate':None,
            'coordinates':None,'coordinatesSource':None,'price':None,'priceUnit':'만원',
            'area':None,'areaKind':None,'exclusiveArea':None,'supplyArea':None,'floor':None,'floorNumber':None,'topFloor':None,
            'tradeType':None,'plans':[],'listingUrls':[],'nearbyUrls':[],
            'reviewEvidence':{'count':0,'advertisedCount':None,'topics':[],'sourceUrls':[],
                              'method':'현재 단지의 공개 후기 링크별 익명 주제 분류 · 감성·대표성 판정 아님'},
            'livingInsights':[],'propertyFacts':{},'warnings':[]}
    if entity:
        result['name']=entity.get('name') or entity.get('title') or entity.get('displayName')
        for key in ('publicAddress','address','roadAddress','roadNameAddress','jibunAddress'):
            values=_references(store,entity.get(key))
            result['address']=_address(values[0] if values else entity.get(key))
            if result['address']:break
        for key in ('publicCoordinate','coordinate','coordinates','location','geo'):
            values=_references(store,entity.get(key))
            coordinate=_coordinate(values[0] if values else None)
            if coordinate:
                result['coordinates']=coordinate;result['coordinatesSource']='현재 URL 단지/매물의 공개 SSR 좌표';break
        if result['coordinates'] is None:
            result['coordinates']=_coordinate(entity)
            if result['coordinates']:result['coordinatesSource']='현재 URL 단지/매물의 공개 SSR 좌표'
        result['households']=_positive_integer(entity,('householdCount','households','totalHouseholdCount','householdNumber'))
        result['approvalDate']=entity.get('buildingApprovalDate') or entity.get('approvalDate') or entity.get('useApprovalDate')
        result['floorNumber']=_integer(entity.get('floor'))
        result['topFloor']=_integer(entity.get('topFloor'))
        result['exclusiveArea']=_number(entity.get('exclusiveArea'))
        result['supplyArea']=_number(entity.get('supplyArea'))
        if result['exclusiveArea'] is not None:
            result['area']=result['exclusiveArea'];result['areaKind']='exclusive'
        elif kind=='article' and _number(entity.get('area')) is not None:
            result['area']=_number(entity['area']);result['areaKind']='source-reported-unspecified'
        for sales in _references(store,entity.get('salesTypeV3')):
            if isinstance(sales,dict) and sales.get('type')=='APART':result['housingType']='아파트'
        if kind=='article':
            for trade in _references(store,entity.get('trades')):
                if isinstance(trade,dict) and trade.get('__typename')=='BuyTrade':
                    amount=_integer(trade.get('price'))
                    if amount and amount>0:result['price']=amount;result['tradeType']='매매';break
    if ld:
        result['name']=result['name'] or ld.get('name')
        result['address']=result['address'] or _address(ld.get('address'))
        coordinate=_coordinate(ld.get('geo'))
        if coordinate and result['coordinates'] is None:
            result['coordinates']=coordinate;result['coordinatesSource']='현재 URL 객체의 공개 JSON-LD 좌표'
        offers=ld.get('offers',[])
        if isinstance(offers,dict):offers=[offers]
        for offer in offers:
            if not isinstance(offer,dict):continue
            value=_number(offer.get('price'))
            currency=str(offer.get('priceCurrency','')).upper()
            if result['price'] is None and value and currency=='KRW':
                # Schema.org KRW prices are won, unlike public Relay trade prices.
                in_manwon=Decimal(str(offer['price']).replace(',',''))/10000
                if in_manwon==in_manwon.to_integral_value():
                    result['price']=int(in_manwon)
        props=ld.get('additionalProperty',[])
        if isinstance(props,dict):props=[props]
        for prop in props:
            if not isinstance(prop,dict):continue
            key,value=prop.get('name'),prop.get('value')
            if key=='floor':result['floorNumber']=result['floorNumber'] if result['floorNumber'] is not None else _integer(value)
            if key=='topFloor':result['topFloor']=result['topFloor'] if result['topFloor'] is not None else _integer(value)
            if key in ('exclusiveArea','exclusiveAreaM2') and result['exclusiveArea'] is None:result['exclusiveArea']=_number(value)
        # The public Product listing links to its own Apartment/Place entity.
        # Follow that exact @id, never a nearby listing's geo/floor/area.
        linked_id=(ld.get('mainEntity') or {}).get('@id') if isinstance(ld.get('mainEntity'),dict) else None
        linked_nodes=[n for n in ld_nodes if linked_id and n.get('@id')==linked_id]
        place=max(linked_nodes,key=lambda n:len(n)) if linked_nodes else None
        property_ld=place or ld
        if place:
            result['address']=result['address'] or _address(place.get('address'))
            if result['coordinates'] is None:
                result['coordinates']=_coordinate(place.get('geo'))
                if result['coordinates']:result['coordinatesSource']='현재 매물에 연결된 공개 JSON-LD 위치'
        if kind=='complex':result['households']=result['households'] or _integer(ld.get('numberOfAccommodationUnits'))
        for prop in property_ld.get('additionalProperty',[]):
            if not isinstance(prop,dict):continue
            key,value=prop.get('name'),prop.get('value')
            if key in ('floor','topFloor'):
                digit=re.match(r'^(-?\d+)(?:층)?$',str(value).strip())
                if digit:result['floorNumber' if key=='floor' else 'topFloor']=int(digit[1])
            if key=='approvalDate':result['approvalDate']=result['approvalDate'] or value
            if key=='supplyArea':
                area=re.match(r'([\d.]+)',str(value))
                if area:result['supplyArea']=float(area[1])
            if key=='propertyType':result['housingType']=result['housingType'] or value
        description=str(ld.get('description',''))
        exact=re.search(r'전용\s*면적\s*([\d.]+)\s*㎡',description)
        if exact:result['exclusiveArea']=float(exact[1])
        elif kind=='article' and result['area'] is None:
            size=property_ld.get('floorSize',{})
            if isinstance(size,dict):result['area']=_number(size.get('value'));result['areaKind']='source-reported-unspecified'
    if kind=='complex':
        for node in ld_nodes:
            if str(node.get('@type','')).lower()!='question':continue
            question=str(node.get('name',''));answer=node.get('acceptedAnswer',{})
            if not isinstance(answer,dict):continue
            text=str(answer.get('text',''))
            if any(term in question for term in ('밤에 주차','실내로 연결','층간소음','실제 살아본')) and text:
                result['livingInsights'].append({'question':question,'summary':text[:180],'sourceUrl':source_url,'kind':'portal-published-survey-summary'})
    if title and kind=='complex':result['name']=result['name'] or re.sub(r'^\S+동\s+','',title)
    elif title:result['name']=result['name'] or title
    # Text fallback is restricted to primary property headings and label pairs.
    if kind=='article' and result['price'] is None:
        for node in body:
            if node.tag in ('h1','h2'):
                amount=_money(node.text(public=True))
                if amount:result['price']=amount;result['tradeType']='매매';break
    address=re.search(r'(?:경기도|경기)\s+성남시\s+분당구\s+(?:[가-힣]+동\s+\d+(?:-\d+)?|[가-힣\d]+(?:로|길)(?:\d+번길)?\s+\d+(?:-\d+)?)',body_text)
    if address and not result['address']:result['address']=address[0]
    if result['address']:
        dong=re.search(r'([가-힣]+동)(?:\s|$)',result['address'])
        if dong:result['legalDong']=dong[1]
    if result['legalDong'] is None and title:
        dong=re.match(r'([가-힣]+동)\s+',title)
        if dong:result['legalDong']=dong[1]
    type_match=re.search(r'(아파트|주상복합|오피스텔|연립|빌라)\s*[·ㆍ|]?\s*([\d,]+)\s*세대',body_text)
    if type_match:
        result['housingType']=result['housingType'] or type_match[1]
        result['households']=result['households'] if result['households'] is not None else int(type_match[2].replace(',',''))
    approval=re.search(r'(\d{4})[.년-]\s*(\d{1,2})[.월-]\s*(\d{1,2})일?\s*사용승인',body_text)
    if approval and not result['approvalDate']:result['approvalDate']='-'.join((approval[1],approval[2].zfill(2),approval[3].zfill(2)))
    exclusive=re.search(r'전용\s*(?:면적)?\s*([\d.]+)\s*(?:m²|m2|㎡|m\^2)',body_text,re.I)
    if kind=='complex' and exclusive and result['exclusiveArea'] is None:result['exclusiveArea']=float(exclusive[1])
    if kind=='article' and result['exclusiveArea'] is None:
        for node in body:
            if node.tag not in ('p','dt','dd','span'):continue
            labelled=re.fullmatch(r'전용\s*(?:면적)?\s*([\d.]+)\s*(?:m²|m2|㎡|m\^2)',node.text(public=True),re.I)
            if labelled:result['exclusiveArea']=float(labelled[1]);break
    if result['exclusiveArea'] is not None:result['area']=result['exclusiveArea'];result['areaKind']='exclusive'
    if kind=='article' and result['floorNumber'] is None:
        floor=re.search(r'(\d+)\s*층\s*/\s*(\d+)\s*층',body_text)
        if floor:result['floorNumber'],result['topFloor']=int(floor[1]),int(floor[2])
    if result['floorNumber'] is not None:result['floor']=str(result['floorNumber'])+'/'+str(result['topFloor'] or '?')
    structured_plans=[]
    if entity and kind=='complex':
        for danji in _references(store,entity.get('proptierDanji')):
            if not isinstance(danji,dict):continue
            for address in _references(store,danji.get('doroAddrs')):
                if isinstance(address,dict) and address.get('jibunAddr'):result['address']=address['jibunAddr'];break
            result['propertyFacts']={k:danji[k] for k in ['heatMthd','floorSpaceIdx','buildingCoverage','constructorName','totParkingCnt','hsehParkingCnt','minFloor','maxFloor','heatfuel'] if danji.get(k) is not None}
            for group in _references(store,danji.get('exclusiveAreaGroups')):
                if not isinstance(group,dict):continue
                for info in _references(store,group.get('pyInfos')):
                    if not isinstance(info,dict):continue
                    area=_number(info.get('exclusiveArea'))
                    if not area or area<=0:continue
                    for field,variant in [('basicFloorPlanImage','기본형'),('extFloorPlanImage','확장형')]:
                        image=info.get(field);urls=[]
                        if isinstance(image,str):urls=[image]
                        for image_record in _references(store,image):
                            if isinstance(image_record,dict):urls.extend(image_record.get(k) for k in ['url','originalUrl','src','imageUrl'] if isinstance(image_record.get(k),str))
                        for image_url in urls:
                            if not image_url.startswith('https://'):continue
                            structured_plans.append({'url':image_url,'exclusiveArea':area,'supplyArea':_number(info.get('supplyArea')),'typeLabel':str(info.get('ptp') or info.get('ptpCd') or ''),'typeCode':info.get('ptpCd'),'variant':variant,'rooms':_integer(info.get('roomCnt')),'bathrooms':_integer(info.get('bathCnt')),'alt':f'전용 {area}㎡ {variant} 원본 평면도','sourceUrl':source_url,'typeMatch':'exact-source-type-area','rights':'원문 이미지 직접 연결 · 재배포 권한 미확인'})
    reviews={};topic_counts={};listings=set();nearby=set();plans={}
    primary_nodes={id(node) for node in body}
    # Whole-document links are safe only when the target complex ID is explicit.
    for node in document.root.descendants():
        if node.tag=='a':
            href=urljoin(source_url,node.attrs.get('href',''))
            parsed=urlparse(href)
            if parsed.netloc!='realty.daangn.com':continue
            if re.fullmatch(r'/articles/\d+/?',parsed.path) and kind=='complex' and id(node) in primary_nodes:listings.add(href.split('?')[0])
            if re.fullmatch(r'/complexes/\d+/?',parsed.path) and not parsed.path.rstrip('/').endswith('/'+target):nearby.add(href.split('?')[0])
            if re.fullmatch(r'/complexes/'+target+r'/reviews/\d+/?',parsed.path):reviews[href.split('?')[0]]=node.text(public=True)
            if re.fullmatch(r'/complexes/'+target+r'/topics/[a-z-]+/?',parsed.path):
                label=node.text(public=True)
                count=re.search(r'([가-힣·]+)\s*[:：]\s*(\d+)',label)
                if count:topic_counts[count[1]]=int(count[2])
        if kind=='complex' and id(node) in primary_nodes and node.tag=='img' and re.search(r'평면|floor.?plan',node.attrs.get('alt',''),re.I):
            href=urljoin(source_url,node.attrs.get('src') or node.attrs.get('data-src',''))
            if urlparse(href).scheme in ('https','http'):
                plans[href]={'url':href,'alt':node.attrs.get('alt'),'sourceUrl':source_url,
                             'exclusiveArea':result['exclusiveArea'],'typeMatch':'selected-source-area-only',
                             'rights':'원문 연결 · 재배포 권한 미확인'}
    result['listingUrls']=sorted(listings)
    result['nearbyUrls']=sorted(nearby)
    result['plans']=structured_plans or list(plans.values())
    if entity and kind=='complex' and not structured_plans:
        for plan in result['plans']:plan['sourceAreaLabel']=plan['exclusiveArea'];plan['exclusiveArea']=None;plan['typeMatch']='rounded-display-area-unverified'
    result['reviewEvidence']['count']=len(reviews)
    result['reviewEvidence']['sourceUrls']=sorted(reviews)
    result['reviewEvidence']['topics']=[{'topic':topic,'mentions':sum(any(word in snippet for word in words) for snippet in reviews.values()),
                                        'sourceAdvertisedCount':topic_counts.get(topic)} for topic,words in TOPICS.items()]
    count=re.search(r'살아본\s*후기\s*(\d+)',body_text)
    if count:result['reviewEvidence']['advertisedCount']=int(count[1])
    if entity is None:result['warnings'].append('URL에 대응하는 단일 SSR 엔티티를 식별하지 못함; 주변 객체의 값은 사용하지 않음')
    if result['price'] is None and kind=='article':result['warnings'].append('현재 매물의 명시적 매매가격 미확보')
    if result['coordinates'] is None:result['warnings'].append('현재 단지/매물에 귀속된 구조화 좌표 미확보')
    return result
