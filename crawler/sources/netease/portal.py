"""网易招聘调度：hr 列表之外，实习含专项批次，校招含互娱、互联网和雷火。"""
from crawler.sources.base import SourceError
from crawler.sources.netease.client import NeteaseCampusClient, NeteaseClient, NeteaseLeihuoClient

PORTALS = ('society', 'internship', 'dispatch', 'campus')
HR_PORTALS = ('society', 'internship', 'dispatch')

# 日常实习仍走 hr.163.com，batch_id 为空，避免改写已有指纹。
INTERNSHIP_BATCHES = (
    {'kind': 'hr', 'batch_id': '', 'batch_name': '日常实习生'},
    {'kind': 'campus', 'site': 'game', 'project_id': '104', 'batch_name': '网易互娱精英实习生'},
    {'kind': 'campus', 'site': 'campus', 'project_id': '105', 'batch_name': '网易云音乐设计精英实习生'},
    {'kind': 'campus', 'site': 'game', 'project_id': '75', 'batch_name': '蛋仔派对AI实习生'},
)
CAMPUS_BATCHES = (
    {'kind': 'campus', 'site': 'game', 'project_id': '102', 'batch_name': '网易互娱2027校园招聘'},
    {'kind': 'campus', 'site': 'campus', 'project_id': '103', 'batch_name': '网易互联网2027校园招聘'},
    {'kind': 'leihuo', 'site': 'leihuo', 'project_id': '77', 'batch_name': '网易雷火2027校园招聘'},
)


def batches_for(portal):
    if portal in {'society', 'dispatch'}:
        return ({'kind': 'hr', 'batch_id': '', 'batch_name': None},)
    if portal == 'internship':
        return INTERNSHIP_BATCHES
    if portal == 'campus':
        return CAMPUS_BATCHES
    raise ValueError('无效的网易招聘形式')


def make_client(portal, batch, page_size=50, queue=None, skip_existing=True):
    kind = batch['kind']
    if kind == 'hr':
        return NeteaseClient(portal, page_size=page_size, queue=queue, skip_existing=skip_existing)
    if kind == 'campus':
        return NeteaseCampusClient(portal, batch['project_id'], batch['site'], batch['batch_name'],
                                   page_size=page_size, queue=queue, skip_existing=skip_existing)
    if kind == 'leihuo':
        return NeteaseLeihuoClient(portal, page_size=page_size, queue=queue, skip_existing=skip_existing)
    raise ValueError('未知的网易批次类型')


def run(portal, full=False, max_pages_incremental=50, request_interval=0.4, queue=None,
        page_size=50, skip_existing=True):
    if portal not in PORTALS:
        raise ValueError('无效的网易招聘形式')
    if not 1 <= page_size <= 50 or max_pages_incremental < 1 or request_interval < 0:
        raise ValueError('无效的分页或请求间隔参数')
    results, failed = [], []
    selected = batches_for(portal)
    for index, batch in enumerate(selected, 1):
        label = batch.get('batch_name') or portal
        print(f'[网易 {portal} {index}/{len(selected)}] {label}', flush=True)
        try:
            client = make_client(portal, batch, page_size=page_size, queue=queue, skip_existing=skip_existing)
            results.append(client.execute(full=full, max_pages=max_pages_incremental,
                                          interval=request_interval, queue=queue))
        except Exception as error:
            marker = batch.get('project_id') or batch.get('batch_id') or portal
            print(f'[ERROR] 网易 {portal} 批次 {marker}: {error}', flush=True)
            failed.append(str(marker))
    if failed:
        raise SourceError('网易失败批次: ' + ', '.join(failed) + '；已提交的页面和其他批次保留')
    return {'batches': results, 'queued': sum(item['queued'] for item in results),
            'new_rows': sum(item['new_rows'] for item in results),
            'complete': all(item['complete'] for item in results)}
