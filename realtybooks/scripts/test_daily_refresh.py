import unittest
from daily_refresh import acceptable
class GuardTests(unittest.TestCase):
 def test_preserves_failed_or_empty_sources(self):
  old={'rows':[{}]*100}
  self.assertFalse(acceptable(old,{'error':'timeout'}));self.assertFalse(acceptable(old,{'rows':[]}));self.assertFalse(acceptable(old,{'rows':[{}]*50}))
 def test_accepts_valid_growth_and_small_revision(self):
  self.assertTrue(acceptable({'rows':[{}]*100},{'rows':[{}]*110}));self.assertTrue(acceptable({'rows':[{}]*100},{'rows':[{}]*98}))
 def test_metadata_is_not_an_empty_dataset(self):
  self.assertTrue(acceptable({'region':{}},{'region':{'signguCode':'41135'}}))
  self.assertFalse(acceptable({}, {'sources':{'trades':{'status':'failed'}}}))
if __name__=='__main__':unittest.main()
