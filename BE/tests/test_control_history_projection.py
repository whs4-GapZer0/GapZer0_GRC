"""Timeline response contracts; PostgreSQL scoping is tested separately."""
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock
from gapzero.control_history import list_history

class HistoryProjectionTest(unittest.TestCase):
    def row(self,kind,subject,identifier,**extra):
        return dict(id='audit:1',type=kind,subject_type=subject,subject_id=identifier,
                    subject_name=identifier,occurred_at=datetime(2026,10,1,tzinfo=timezone.utc),
                    actor_id=None,actor_name=None,previous_name=None,next_name=None,
                    details={'storage_reference':'SECRET'},summary=None,source='business',
                    evidence_asset_id=None,linked_evidence_title=None,**extra)

    def project(self,row):
        connection=Mock()
        connection.execute.return_value.fetchall.return_value=[row]
        result=list_history(connection,'091000000001',{})['data'][0]
        self.assertNotIn('SECRET',str(result))
        return result

    def test_automatic_collection_has_system_actor_and_test_destination(self):
        result=self.project(self.row('verification.snapshot_collected','test_run','200000000001'))
        self.assertEqual(result['summary'],'검증 결과 수집')
        self.assertIsNone(result['actor'])
        self.assertEqual(result['href'],'/control-items/091000000001?tab=test')

    def test_link_and_unlink_use_evidence_title_and_destination(self):
        for action,label in [('evidence.linked','기존 증적 연결'),('evidence.unlinked','증적 연결 해제')]:
            row=self.row(action,'evidence_link','140000000001')
            row.update(evidence_asset_id='110000000001',linked_evidence_title='Policy')
            result=self.project(row)
            self.assertEqual(result['summary'],label)
            self.assertEqual(result['subject_name'],'Policy')
            self.assertEqual(result['href'],'/evidence?evidence=110000000001')

    def test_parent_assignment_is_distinguished_from_control_assignment(self):
        row=self.row('assignment.changed','instance','034000000001')
        row.update(previous_name='Alice',next_name='Bob')
        result=self.project(row)
        self.assertEqual(result['summary'],'인스턴스 담당자 변경')
        self.assertEqual(result['transition'],{'from':'Alice','to':'Bob'})
        self.assertEqual(result['href'],'/instances/034000000001')
