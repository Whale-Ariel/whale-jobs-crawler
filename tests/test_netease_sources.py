import tempfile
import unittest
from unittest.mock import Mock

import crawler.sources as ns
from crawler.core.queue import PendingQueue
from crawler.core.schema import COLUMNS
from crawler.sources.base import SourceError
from crawler.sources.netease.client import NeteaseCampusClient, NeteaseClient, NeteaseLeihuoClient
from crawler.sources.netease.parser import NeteaseParser
from crawler.sources.netease.portal import CAMPUS_BATCHES, INTERNSHIP_BATCHES, batches_for


HR_POST = {
    'id': 17986, 'name': '游戏关卡策划（归唐）', 'workType': '0', 'firstPostTypeName': '游戏策划',
    'recruitNum': 1, 'requirement': '热爱游戏', 'description': '设计关卡',
    'reqEducationName': '本科', 'firstDepName': '雷火', 'workPlaceNameList': ['杭州'],
    'updateTime': 1710000000000, 'productName': '归唐',
}
CAMPUS_POST = {
    'id': 4920, 'positionName': '服务端开发工程师（统招统分）', 'projectId': 103,
    'positionTypeName': '技术', 'workPlaceName': '杭州,北京', 'interviewCityName': '远程面试',
    'positionDescription': '负责后端研发', 'positionRequirement': '计算机相关专业',
    'isHot': False, 'tagList': [], 'updateTime': 1710000000000,
    '_crawler_id': '4920', '_crawler_batch_id': '103', '_crawler_site': 'campus',
    '_crawler_batch_name': '网易互联网2027校园招聘',
}
GAME_POST = {
    **CAMPUS_POST, 'id': 4731, 'positionName': '游戏研发工程师（客户端/服务端）',
    'projectId': 102, 'workPlaceName': '杭州,上海,广州', '_crawler_id': '4731',
    '_crawler_batch_id': '102', '_crawler_site': 'game',
    '_crawler_batch_name': '网易互娱2027校园招聘',
}
LEIHUO_POST = {
    'job_code': 'PO1000087', 'job_name': '虚拟世界架构师（游戏战斗策划）',
    'job_description': '设计战斗机制', 'job_requirement': '热爱游戏',
    'ehr_job_id': 3738, 'ehr_project_id': 77, 'category_name': '游戏策划',
    'department_name': '雷火事业群', 'work_place_name': '杭州', 'type_name': '全职',
    'job_detail_url': 'https://campus.163.com/app/detail/index?id=3738&projectId=77',
    '_crawler_id': '3738', '_crawler_batch_id': '77', '_crawler_site': 'leihuo',
    '_crawler_batch_name': '网易雷火2027校园招聘',
}


class NeteaseParserTests(unittest.TestCase):
    def test_hr_society_keeps_legacy_identity(self):
        row = NeteaseParser().parse({**HR_POST, '_crawler_id': '17986'}, 'society')
        self.assertEqual(set(row), set(COLUMNS))
        self.assertEqual(row['job_id'], '17986')
        self.assertEqual(row['batch_id'], '')
        self.assertEqual(row['source_site'], '')
        self.assertEqual(row['job_url'], 'https://hr.163.com/job-detail.html?id=17986&lang=zh')
        self.assertEqual(row['city_name'], '杭州')
        self.assertNotIn('_crawler_id', row['raw_data'])

    def test_hr_rejects_mismatched_work_type(self):
        with self.assertRaises(SourceError):
            NeteaseParser().parse({**HR_POST, 'workType': '1', '_crawler_id': '17986'}, 'society')

    def test_campus_and_game_urls_split_cities_and_keep_project(self):
        campus = NeteaseParser().parse(CAMPUS_POST, 'campus')
        game = NeteaseParser().parse(GAME_POST, 'campus')
        self.assertEqual(set(campus), set(COLUMNS))
        self.assertEqual(campus['batch_id'], '103')
        self.assertEqual(campus['source_site'], 'campus')
        self.assertEqual(campus['city_list'], ['杭州', '北京'])
        self.assertEqual(campus['job_url'], 'https://campus.163.com/app/detail/index?id=4920&projectId=103')
        self.assertEqual(campus['business_units'], [])
        self.assertIsNone(campus['business_unit'])
        self.assertNotIn('_crawler_batch_id', campus['raw_data'])
        self.assertEqual(game['job_url'], 'https://campus.game.163.com/app/detail/index?id=4731&projectId=102')
        self.assertEqual(game['city_list'], ['杭州', '上海', '广州'])

    def test_campus_rejects_wrong_project(self):
        with self.assertRaises(SourceError):
            NeteaseParser().parse({**CAMPUS_POST, 'projectId': 102}, 'campus')

    def test_leihuo_uses_ehr_id_and_official_department(self):
        row = NeteaseParser().parse(LEIHUO_POST, 'campus')
        self.assertEqual(row['job_id'], '3738')
        self.assertEqual(row['job_code'], 'PO1000087')
        self.assertEqual(row['batch_id'], '77')
        self.assertEqual(row['source_site'], 'leihuo')
        self.assertEqual(row['business_unit'], '雷火事业群')
        self.assertEqual(row['job_url'], LEIHUO_POST['job_detail_url'])

    def test_same_numeric_id_is_isolated_by_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            queue = PendingQueue(directory + '/q.db')
            hr = NeteaseParser().parse({**HR_POST, 'id': 3738, 'workType': '1', '_crawler_id': '3738'}, 'internship')
            campus = NeteaseParser().parse({**CAMPUS_POST, 'id': 3738, '_crawler_id': '3738'}, 'campus')
            leihuo = NeteaseParser().parse(LEIHUO_POST, 'campus')
            queue.enqueue([hr], 'netease', 'internship')
            queue.enqueue([campus], 'netease', 'campus')
            queue.enqueue([leihuo], 'netease', 'campus')
            self.assertEqual(queue.pending_count(), 3)
            self.assertTrue(queue.contains('netease', 'internship', '3738'))
            self.assertTrue(queue.contains('netease', 'campus', '3738', batch_id='103', source_site='campus'))
            self.assertTrue(queue.contains('netease', 'campus', '3738', batch_id='77', source_site='leihuo'))


class NeteaseClientTests(unittest.TestCase):
    def test_portals_and_batches_cover_zip_channels(self):
        self.assertEqual(ns.CLIENTS['netease'].portals, ('society', 'internship', 'dispatch', 'campus'))
        self.assertEqual([batch['project_id'] for batch in CAMPUS_BATCHES], ['102', '103', '77'])
        self.assertEqual([batch.get('project_id') or '' for batch in INTERNSHIP_BATCHES], ['', '104', '105', '75'])
        self.assertEqual(batches_for('society')[0]['kind'], 'hr')

    def test_campus_client_reads_get_list_and_checks_code(self):
        client = NeteaseCampusClient('campus', '103', 'campus', '网易互联网2027校园招聘')
        client.request = Mock(return_value={'code': 200, 'data': {'total': 1, 'list': [{'id': 4920, 'positionName': '岗位'}]}})
        jobs, total = client.fetch(1)
        self.assertEqual((total, jobs[0]['_crawler_id'], jobs[0]['_crawler_batch_id']), (1, '4920', '103'))
        self.assertIn('projectId=103', client.request.call_args.args[0])
        self.assertEqual(client.namespace, 'netease_campus_103')
        self.assertEqual(client.context()['source_site'], 'campus')

        client.request = Mock(return_value={'code': 406, 'msg': '当前用户未登录'})
        with self.assertRaises(SourceError):
            client.fetch(1)

    def test_leihuo_client_uses_ehr_job_id(self):
        client = NeteaseLeihuoClient('campus')
        client.request = Mock(return_value={'status': 200, 'data': {'count_number': 1, 'apply_job_list': [
            {'ehr_job_id': 3738, 'job_code': 'PO1000087', 'ehr_project_id': 77, 'job_name': '岗位'}
        ]}})
        jobs, total = client.fetch(1)
        self.assertEqual((total, jobs[0]['id'], jobs[0]['_crawler_id']), (1, '3738', '3738'))
        self.assertIn('project_id=77', client.request.call_args.args[0])

    def test_hr_client_keeps_society_namespace(self):
        client = NeteaseClient('society')
        self.assertEqual(client.namespace, 'netease_society')
        self.assertEqual(client.batch_id, '')
