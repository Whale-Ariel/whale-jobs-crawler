"""网易公开职位列表：hr.163.com 社招/实习/派遣，以及校招与专项实习项目。"""
import time
import urllib.parse

from crawler.sources.base import LenientSource, SourceError
from crawler.sources.netease.parser import NeteaseParser

HR_WORK_TYPES = {'society': '0', 'internship': '1', 'dispatch': '2'}
CAMPUS_SITES = {
    'campus': {
        'host': 'https://campus.163.com',
        'entry': 'https://campus.163.com/app/job/position?id={project_id}',
    },
    'game': {
        'host': 'https://campus.game.163.com',
        'entry': 'https://campus.game.163.com/app/job/position?id={project_id}',
    },
}


class NeteaseClient(LenientSource):
    source = 'netease'
    portals = ('society', 'internship', 'dispatch', 'campus')
    entries = {
        'society': 'https://hr.163.com/job-list.html?workType=0',
        'internship': 'https://hr.163.com/job-list.html?workType=1',
        'dispatch': 'https://hr.163.com/job-list.html?workType=2',
    }

    def load_page(self, page):
        if self.portal not in HR_WORK_TYPES:
            raise SourceError('网易 hr.163.com 客户端不支持该招聘形式')
        result = self.request('https://hr.163.com/api/hr163/position/queryPage', {
            'currentPage': page, 'pageSize': self.page_size, 'sortType': 2,
            'workType': HR_WORK_TYPES[self.portal],
        })
        if result.get('code') != 200:
            raise SourceError('网易返回错误：' + str(result.get('msg')))
        data = result.get('data')
        if not isinstance(data, dict):
            raise SourceError('接口数据结构缺失')
        return data.get('list'), data.get('total'), 'id'

    def parse(self, job):
        return NeteaseParser().parse(job, self.portal)


class NeteaseCampusClient(LenientSource):
    """campus.163.com / campus.game.163.com 的项目列表。"""

    source = 'netease'
    portals = ('campus', 'internship')

    def __init__(self, portal, project_id, site, batch_name, page_size=50, queue=None, skip_existing=True):
        if site not in CAMPUS_SITES:
            raise ValueError('不支持的网易校招站点')
        self.project_id = str(project_id)
        self.site = site
        self.batch_name = batch_name
        self.batch_ids = {portal: self.project_id}
        super().__init__(portal, page_size=page_size, queue=queue, skip_existing=skip_existing)
        self.entry_url = CAMPUS_SITES[site]['entry'].format(project_id=self.project_id)

    def context(self):
        return {'batch_id': self.batch_id, 'batch_name': self.batch_name, 'source_site': self.site}

    def load_page(self, page):
        host = CAMPUS_SITES[self.site]['host']
        query = urllib.parse.urlencode({
            'pageSize': self.page_size, 'currentPage': page,
            'projectId': self.project_id, 'timeStamp': int(time.time() * 1000),
        })
        result = self.request(f'{host}/api/campuspc/position/getJobList?{query}', headers={
            'Origin': host, 'Referer': self.entry_url,
        })
        if result.get('code') != 200:
            raise SourceError('网易校招返回错误：' + str(result.get('msg')))
        data = result.get('data')
        if not isinstance(data, dict):
            raise SourceError('接口数据结构缺失')
        return data.get('list'), data.get('total'), 'id'

    def decorate(self, jobs, ids):
        return [{**job, '_crawler_batch_id': self.batch_id, '_crawler_site': self.site,
                 '_crawler_batch_name': self.batch_name} for job in jobs]

    def parse(self, job):
        return NeteaseParser().parse(job, self.portal)


class NeteaseLeihuoClient(LenientSource):
    """网易雷火校招列表。详情链使用 ehr_job_id。"""

    source = 'netease'
    portals = ('campus',)
    project_id = '77'
    site = 'leihuo'
    batch_name = '网易雷火2027校园招聘'

    def __init__(self, portal, page_size=50, queue=None, skip_existing=True):
        self.batch_ids = {portal: self.project_id}
        super().__init__(portal, page_size=page_size, queue=queue, skip_existing=skip_existing)
        self.entry_url = 'https://leihuo.163.com/campus/'

    def context(self):
        return {'batch_id': self.batch_id, 'batch_name': self.batch_name, 'source_site': self.site}

    def load_page(self, page):
        query = urllib.parse.urlencode({
            'job_name': '', 'page_size': self.page_size,
            'page_number': page, 'project_id': self.project_id,
        })
        result = self.request(
            'https://xiaozhao.leihuo.netease.com/api/apply/job/list/show?' + query,
            headers={'Origin': 'https://leihuo.163.com', 'Referer': self.entry_url},
        )
        if result.get('status') != 200:
            raise SourceError('网易雷火返回错误：' + str(result.get('msg')))
        data = result.get('data')
        if not isinstance(data, dict):
            raise SourceError('接口数据结构缺失')
        return data.get('apply_job_list'), data.get('count_number'), 'ehr_job_id'

    def decorate(self, jobs, ids):
        return [{**job, '_crawler_batch_id': self.batch_id, '_crawler_site': self.site,
                 '_crawler_batch_name': self.batch_name} for job in jobs]

    def parse(self, job):
        return NeteaseParser().parse(job, self.portal)
