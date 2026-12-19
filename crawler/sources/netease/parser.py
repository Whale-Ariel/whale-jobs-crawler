"""网易岗位字段。hr 列表核用工类型，校招与专项核项目号，雷火用 ehr_job_id。"""
from crawler.core.text import names, place_names, timestamp
from crawler.sources.base import JobParser, SourceError, public_raw

HR_WORK_TYPES = {'society': '0', 'internship': '1', 'dispatch': '2'}
DETAIL_HOSTS = {
    'campus': 'https://campus.163.com',
    'leihuo': 'https://campus.163.com',
    'game': 'https://campus.game.163.com',
}


class NeteaseParser(JobParser):
    source = 'netease'

    def parse(self, post, portal):
        if post.get('ehr_job_id') or post.get('job_code'):
            return self.parse_leihuo(post, portal)
        if post.get('projectId') is not None and post.get('positionName') is not None:
            return self.parse_campus(post, portal)
        return self.parse_hr(post, portal)

    def parse_hr(self, post, portal):
        job_id = str(post.get('_crawler_id') or post.get('id') or '')
        row = self.blank(portal, public_raw(post))
        row.update(title=post.get('name'), description=post.get('description'), requirement=post.get('requirement'))
        expected = HR_WORK_TYPES.get(portal)
        if expected is None or str(post.get('workType')) != expected:
            raise SourceError('网易接口返回的用工类型与请求不一致')
        row.update(job_url=f'https://hr.163.com/job-detail.html?id={job_id}&lang=zh',
                   job_category_name=post.get('firstPostTypeName'), required_degree=post.get('reqEducationName'),
                   head_count=post.get('recruitNum'), publish_time=timestamp(post.get('updateTime')),
                   sub_title=post.get('productName'))
        self.places(row, names(post.get('workPlaceNameList')), names(post.get('firstDepName')))
        return self.require(row, job_id)

    def parse_campus(self, post, portal):
        job_id = str(post.get('_crawler_id') or post.get('id') or '')
        batch_id = str(post.get('_crawler_batch_id') or post.get('projectId') or '')
        site = post.get('_crawler_site') or ('game' if str(post.get('projectId')) in {'75', '102', '104'} else 'campus')
        row = self.blank(portal, public_raw(post), batch_id)
        if str(post.get('projectId')) != batch_id:
            raise SourceError('网易校招接口返回的项目号与请求不一致')
        host = DETAIL_HOSTS.get(site)
        if not host:
            raise SourceError('网易校招站点未知')
        row.update(title=post.get('positionName'), description=post.get('positionDescription'),
                   requirement=post.get('positionRequirement'), job_category_name=post.get('positionTypeName'),
                   job_hot_flag=bool(post.get('isHot')) if post.get('isHot') is not None else None,
                   publish_time=timestamp(post.get('updateTime')),
                   job_url=f'{host}/app/detail/index?id={job_id}&projectId={batch_id}',
                   source_site=site, batch_name=post.get('_crawler_batch_name'))
        self.places(row, place_names(post.get('workPlaceName')), [])
        return self.require(row, job_id)

    def parse_leihuo(self, post, portal):
        job_id = str(post.get('_crawler_id') or post.get('ehr_job_id') or '')
        batch_id = str(post.get('_crawler_batch_id') or post.get('ehr_project_id') or '')
        row = self.blank(portal, public_raw(post), batch_id)
        if str(post.get('ehr_project_id')) != batch_id:
            raise SourceError('网易雷火接口返回的项目号与请求不一致')
        job_url = post.get('job_detail_url') or f'https://campus.163.com/app/detail/index?id={job_id}&projectId={batch_id}'
        row.update(title=post.get('job_name'), description=post.get('job_description'),
                   requirement=post.get('job_requirement'), job_code=post.get('job_code'),
                   job_category_name=post.get('category_name'), recruit_type_name=post.get('type_name'),
                   job_url=job_url, source_site=post.get('_crawler_site') or 'leihuo',
                   batch_name=post.get('_crawler_batch_name'))
        self.places(row, place_names(post.get('work_place_name')), names(post.get('department_name')))
        return self.require(row, job_id)
