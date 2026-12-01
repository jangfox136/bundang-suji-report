import json
import unittest

from portal_parser import parse_relay, parse_property_page


def embedded(records,encoded=False):
    value=json.dumps(records,ensure_ascii=False)
    if encoded:value=json.dumps(value,ensure_ascii=False)
    return '<script>window.RELAY_STORE = '+value+';</script>'


class PublicPropertyParserTest(unittest.TestCase):
    def test_embedded_store_accepts_string_and_object_without_eval(self):
        records={'client:root':{'__typename':'Query'},'article:1':{'__typename':'Article','originalId':'1'}}
        self.assertEqual(parse_relay(embedded(records)),records)
        self.assertEqual(parse_relay(embedded(records,True)),records)
        self.assertEqual(parse_relay('<script>window.RELAY_STORE = badFunction();</script>'),{})

    def test_primary_article_price_uses_exact_id_not_first_nearby_record(self):
        records={
            'article:999':{'__typename':'Article','originalId':'999','trades':{'__refs':['trade:999']},'publicCoordinate':{'__ref':'coord:999'}},
            'trade:999':{'__typename':'BuyTrade','price':990000},'coord:999':{'latitude':36.7,'longitude':126.4},
            'article:123':{'__typename':'Article','originalId':'123','name':'구미동 아파트','exclusiveArea':'49.8300','floor':'13','topFloor':'15',
                           'publicAddress':'경기도 성남시 분당구 구미동 202','trades':{'__refs':['trade:123']},'publicCoordinate':{'__ref':'coord:123'}},
            'trade:123':{'__typename':'BuyTrade','price':123000},'coord:123':{'latitude':37.34,'longitude':127.11},
        }
        html='<h1>구미동 아파트 매매 12억 3,000만원</h1>'+embedded(records,True)
        result=parse_property_page(html,'https://realty.daangn.com/articles/123')
        self.assertEqual(result['price'],123000)
        self.assertEqual(result['coordinates'],[127.11,37.34])
        self.assertEqual(result['area'],49.83)
        self.assertEqual(result['floor'],'13/15')
        self.assertEqual(result['legalDong'],'구미동')

    def test_json_ld_krw_prices_converted_to_manwon_and_target_scoped(self):
        nodes=[{'@type':'Product','name':'다른 매물','offers':{'price':9990000000,'priceCurrency':'KRW'}},
               {'@type':'Product','name':'내 매물','url':'https://realty.daangn.com/articles/123',
                'offers':{'price':'1,230,000,000','priceCurrency':'KRW'},
                'additionalProperty':[{'name':'floor','value':13},{'name':'topFloor','value':15}]}]
        html='<h1>내 매물</h1><script type="application/ld+json">'+json.dumps(nodes,ensure_ascii=False)+'</script>'
        result=parse_property_page(html,'https://realty.daangn.com/articles/123')
        self.assertEqual(result['price'],123000)
        self.assertEqual(result['floor'],'13/15')

    def test_unlabelled_ld_currency_does_not_guess_units(self):
        node={'@type':'Product','name':'내 매물','offers':{'price':123000}}
        html='<h1>내 매물</h1><script type="application/ld+json">'+json.dumps(node)+'</script>'
        result=parse_property_page(html,'https://realty.daangn.com/articles/123')
        self.assertIsNone(result['price'])

    def test_nearby_prices_and_coordinates_cannot_fill_unknown_property(self):
        records={'article:999':{'__typename':'Article','originalId':'999','latitude':37.35,'longitude':127.10,'trades':{'__refs':['t999']}},
                 't999':{'__typename':'BuyTrade','price':990000}}
        html='<h1>현재 매물</h1><h2>비슷한 조건의 매물 더보기</h2><h2>매매 99억원</h2>'+embedded(records)
        result=parse_property_page(html,'https://realty.daangn.com/articles/123')
        self.assertIsNone(result['price'])
        self.assertIsNone(result['coordinates'])

    def test_review_topics_are_anonymous_and_scoped_and_plans_keep_type(self):
        html='''<h1>구미동 무지개2단지LG</h1><p>아파트 · 888세대 · 1995.08.17 사용승인일</p>
          <p>경기 성남시 분당구 구미로 50</p><h2>매물</h2><a href="/articles/123">구미동 매물</a>
          <p>전용 면적 84m²</p><img alt="기본 평면도" src="https://images.example/84.png">
          <h2>무지개2단지LG 살아본 후기 24</h2>
          <a href="/complexes/15125522/topics/transportation">교통: 10</a>
          <a href="/complexes/15125522/reviews/1">저장금지닉네임 교통이 편하고 탄천 산책이 좋아요</a>
          <a href="/complexes/15125522/reviews/2">개인정보없는본문 주차가 불편해요</a>
          <a href="/complexes/999/reviews/1">누수와 소음과 주차</a>
          <h2>구미동 근처 단지</h2><a href="/articles/999">다른 단지 매매</a>
          <img alt="기본 평면도" src="https://images.example/unrelated.png">'''
        result=parse_property_page(html,'https://realty.daangn.com/complexes/15125522')
        self.assertEqual(result['name'],'무지개2단지LG')
        self.assertEqual(result['legalDong'],'구미동')
        self.assertEqual(result['households'],888)
        self.assertEqual(result['approvalDate'],'1995-08-17')
        self.assertEqual(result['listingUrls'],['https://realty.daangn.com/articles/123'])
        self.assertEqual(len(result['plans']),1)
        self.assertEqual(result['plans'][0]['exclusiveArea'],84.0)
        self.assertEqual(result['reviewEvidence']['count'],2)
        self.assertEqual(result['reviewEvidence']['advertisedCount'],24)
        topics={x['topic']:x for x in result['reviewEvidence']['topics']}
        self.assertEqual(topics['교통']['mentions'],1)
        self.assertEqual(topics['교통']['sourceAdvertisedCount'],10)
        self.assertEqual(topics['주차']['mentions'],1)
        output=json.dumps(result,ensure_ascii=False)
        self.assertNotIn('저장금지닉네임',output)
        self.assertNotIn('개인정보없는본문',output)

    def test_primary_heading_is_valid_text_price_fallback(self):
        result=parse_property_page('<h1>구미동 아파트 매매 12억 3,000만원</h1><p>전용면적 49.83㎡</p><p>13층 / 15층</p>',
                                   'https://realty.daangn.com/articles/123')
        self.assertEqual(result['price'],123000)
        self.assertEqual(result['area'],49.83)
        self.assertEqual(result['floor'],'13/15')


if __name__=='__main__':unittest.main()
