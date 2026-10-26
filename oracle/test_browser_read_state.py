"""Regression against Browser Use's real message manager, not a fake LLM."""
import importlib.util
from types import SimpleNamespace
import unittest

@unittest.skipUnless(importlib.util.find_spec('browser_use'), 'Run in the browser venv')
class RealMessageTests(unittest.TestCase):
 def test_count_only_memory_must_not_hide_search_evidence(self):
  from browser_use.agent.views import ActionResult
  from browser_use.agent.message_manager.service import MessageManager
  state=SimpleNamespace(read_state_description='',read_state_images=[],agent_history_items=[])
  result=ActionResult(extracted_content='Definition from the actual opened page',long_term_memory='1 match found')
  manager=SimpleNamespace(state=state)
  MessageManager._update_agent_history_description(manager,result=[result])
  self.assertEqual(state.read_state_description,'')
  result.include_extracted_content_only_once=True
  MessageManager._update_agent_history_description(manager,result=[result])
  self.assertIn('Definition from the actual opened page',state.read_state_description)
if __name__=='__main__':unittest.main()
