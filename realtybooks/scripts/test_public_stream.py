import unittest,json
from public_stream import relay_records,LiteralReader
from portal_parser import parse_property_page
class StreamTests(unittest.TestCase):
 def test_records_and_shared_literal_references(self):
  text='''<script id="$tsr-stream-barrier">$R[0]={relay:$R[1]={"complex":$R[2]={__id:"Complex:123",__typename:$R[3]="Complex",id:"123",name:"단지",coordinate:$R[4]={__ref:"point"}},"point":$R[5]={__id:"point",__typename:"Coordinate",lat:37.3,lon:127.1}}};</script>'''
  records=relay_records(text)
  self.assertEqual(records['point']['lon'],127.1)
  d=parse_property_page('<h1>구미동 단지</h1>'+text,'https://realty.daangn.com/complexes/123')
  self.assertEqual(d['coordinates'],[127.1,37.3])
 def test_never_evaluates_expressions(self):
  for text in ['process.exit(1)','new Function("return 1")()','self.fetch("bad")','(()=>{throw 1})()']:
   with self.assertRaises(ValueError):LiteralReader(text).value(0)
 def test_exact_type_plan_reference_beats_rounded_display(self):
  text='''<h1>구미동 단지</h1><p>전용 84㎡</p><script id="$tsr-stream-barrier">$R[1]={__id:"Complex:123",__typename:"PropComplex",originalId:"123",name:"단지",proptierDanji:$R[2]={__ref:"danji"}};$R[3]={__id:"danji",__typename:"ProptierDanji",exclusiveAreaGroups:$R[4]={__refs:$R[5]=["group"]}};$R[6]={__id:"group",__typename:"ProptierDanjiAreaGroup",pyInfos:$R[7]={__refs:$R[8]=["type49"]}};$R[9]={__id:"type49",__typename:"ProptierPyInfo",exclusiveArea:49.83,supplyArea:70.54,ptp:"70A",basicFloorPlanImage:"https://example.com/49.png",roomCnt:2,bathCnt:1};</script>'''
  d=parse_property_page(text,'https://realty.daangn.com/complexes/123')
  self.assertEqual(d['plans'][0]['exclusiveArea'],49.83);self.assertEqual(d['plans'][0]['typeLabel'],'70A');self.assertEqual(d['plans'][0]['rooms'],2)
 def test_fake_assignments_inside_strings_are_ignored(self):
  text='$R[1]=37;$R[2]="user text $R[1]=999";'
  self.assertEqual(LiteralReader(text).reference(1,0),37)
 def test_own_linked_jsonld_place(self):
  graph={'@graph':[{'@type':['Product','RealEstateListing'],'url':'https://realty.daangn.com/articles/123','name':'매물','description':'전용면적 49.83㎡','offers':{'priceCurrency':'KRW','price':1230000000},'mainEntity':{'@id':'own-place'}},{'@type':'Apartment','@id':'own-place','geo':{'latitude':37.3,'longitude':127.1},'additionalProperty':[{'name':'floor','value':'13층'},{'name':'topFloor','value':'15층'},{'name':'supplyArea','value':'70.54m²'}]},{'@type':'Apartment','url':'https://realty.daangn.com/articles/999','geo':{'latitude':37.4,'longitude':127.2}}]}
  d=parse_property_page('<h1>매물</h1><script type="application/ld+json">'+json.dumps(graph)+'</script>','https://realty.daangn.com/articles/123')
  self.assertEqual(d['price'],123000);self.assertEqual(d['exclusiveArea'],49.83);self.assertEqual(d['coordinates'],[127.1,37.3]);self.assertEqual(d['floor'],'13/15');self.assertEqual(d['supplyArea'],70.54)
if __name__=='__main__':unittest.main()
