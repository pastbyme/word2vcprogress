import requests
from bs4 import BeautifulSoup
import time
import random
import os
from urllib.parse import urljoin

# ==================== 配置 ====================
OUTPUT_FILE = "news_titles.txt"  # 输出文件名
TARGET_COUNT = 10000  # 目标标题数量
REQUEST_DELAY = 2  # 每次请求后的等待时间（秒）
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.107 Safari/537.36"
]
HEADERS = {
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.8,en-US;q=0.5,en;q=0.3',
    'Accept-Encoding': 'gzip, deflate',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
}

# ==================== 新闻源定义 ====================
# 每个源包含名称、种子URL列表、标题选择器、以及可选的标题过滤函数
SOURCES = [
    {
        'name': '新浪新闻',
        'seed_urls': [
            'https://news.sina.com.cn/',
            'https://news.sina.com.cn/china/',
            'https://news.sina.com.cn/world/',
            'https://news.sina.com.cn/society/',
            'https://tech.sina.com.cn/',
            'https://sports.sina.com.cn/'
        ],
        'selector': 'a[target="_blank"]',
        'filter': lambda t: len(t) > 6 and '评论' not in t and '微博' not in t
    },
    {
        'name': '腾讯新闻',
        'seed_urls': [
            'https://news.qq.com/',
            'https://new.qq.com/roll/',
            'https://tech.qq.com/',
            'https://sports.qq.com/'
        ],
        'selector': 'a[target="_blank"]',
        'filter': lambda t: len(t) > 6 and '评论' not in t and '视频' not in t
    },
    {
        'name': '网易新闻',
        'seed_urls': [
            'https://news.163.com/',
            'https://news.163.com/domestic/',
            'https://news.163.com/world/',
            'https://tech.163.com/',
            'https://sports.163.com/'
        ],
        'selector': '.news_title a, .title a, a[href*="news"]',
        'filter': lambda t: len(t) > 6 and '评论' not in t and '专题' not in t
    },
    {
        'name': '搜狐新闻',
        'seed_urls': [
            'https://news.sohu.com/',
            'https://www.sohu.com/c/8/1460',
            'https://www.sohu.com/c/8/1461',
            'https://it.sohu.com/'
        ],
        'selector': 'a[data-role="title"], a[data-spm="title"]',
        'filter': lambda t: len(t) > 6 and '评论' not in t
    },
    {
        'name': '凤凰网',
        'seed_urls': [
            'https://news.ifeng.com/',
            'https://news.ifeng.com/china/',
            'https://news.ifeng.com/world/'
        ],
        'selector': 'a[title]',
        'filter': lambda t: len(t) > 6 and '评论' not in t
    },
    {
        'name': '新华网',
        'seed_urls': [
            'http://www.xinhuanet.com/',
            'http://www.xinhuanet.com/politics/',
            'http://www.xinhuanet.com/world/'
        ],
        'selector': 'a[target="_blank"]',
        'filter': lambda t: len(t) > 6
    },
    {
        'name': '央视网',
        'seed_urls': [
            'https://news.cctv.com/',
            'https://news.cctv.com/china/',
            'https://news.cctv.com/world/'
        ],
        'selector': 'a[target="_blank"]',
        'filter': lambda t: len(t) > 6
    },
{
        'type': 'html',
        'name': '新浪新闻',
        'seed_urls': [
            'https://news.sina.com.cn/',
            'https://news.sina.com.cn/china/',
            'https://news.sina.com.cn/world/',
            'https://tech.sina.com.cn/',
            'https://sports.sina.com.cn/'
        ],
        'selector': 'a[target="_blank"]',
        'filter': lambda t: len(t) > 6 and '评论' not in t
    },
    {
        'type': 'html',
        'name': '人民网',
        'seed_urls': [
            'http://www.people.com.cn/',
            'http://politics.people.com.cn/',
            'http://world.people.com.cn/'
        ],
        'selector': 'a[target="_blank"]',
        'filter': lambda t: len(t) > 6 and '评论' not in t
    },
    {
        'type': 'html',
        'name': '光明网',
        'seed_urls': ['https://www.gmw.cn/'],
        'selector': 'a[target="_blank"]',
        'filter': lambda t: len(t) > 6
    },
    # API源（直接获取JSON）
    {
        'type': 'api',
        'name': '腾讯新闻滚动',
        'api_url': 'https://i.news.qq.com/trpc.qqnews_web.pc_base_server/pc_base_server/getRollData',
        'params': {
            'device_id': 'dummy',
            'offset': 0,
            'limit': 20
        },
        'pagination': {'param': 'offset', 'step': 20},  # 每次增加offset
        'json_path': ['data', 'list'],                  # JSON中标题列表的路径
        'title_field': 'title',                          # 标题字段名
        'filter': lambda t: len(t) > 6
    },
    {
        'type': 'api',
        'name': '网易新闻列表',
        'api_url': 'https://news.163.com/special/0001386F/rank_whole.json',
        'params': {},
        'json_path': [],                                 # 整个列表就是标题数组
        'title_field': 'title',
        'filter': lambda t: len(t) > 6
    },
    # RSS源
    {
        'type': 'rss',
        'name': '中国新闻网RSS',
        'rss_url': 'http://www.chinanews.com.cn/rss/scroll-news.xml',
        'filter': lambda t: len(t) > 6
    },
    {
        'type': 'rss',
        'name': 'BBC中文网RSS',
        'rss_url': 'https://www.bbc.com/zhongwen/simp/index.xml',
        'filter': lambda t: len(t) > 6
    }
]


# ==================== 辅助函数 ====================
def load_existing_titles(file_path):
    """从文件加载已有标题（用于断点续存）"""
    if not os.path.exists(file_path):
        return set()
    with open(file_path, 'r', encoding='utf-8') as f:
        return {line.strip() for line in f if line.strip()}


def save_titles(file_path, titles_set, mode='a'):
    """将新标题追加到文件，并返回已保存的标题集合"""
    # 将集合转换为列表并排序（可选）
    new_titles = list(titles_set)
    with open(file_path, mode, encoding='utf-8') as f:
        for title in new_titles:
            f.write(title + '\n')
    return set(new_titles)


def fetch_titles_from_url(url, selector, filter_func):
    """
    从单个URL提取符合过滤条件的标题
    返回标题列表（未去重）
    """
    titles = []
    try:
        headers = HEADERS.copy()
        headers['User-Agent'] = random.choice(USER_AGENTS)
        response = requests.get(url, headers=headers, timeout=10)
        response.encoding = 'utf-8'  # 或根据响应自动判断
        if response.status_code != 200:
            print(f"请求失败: {url} 状态码 {response.status_code}")
            return []
        soup = BeautifulSoup(response.text, 'html.parser')
        # 根据选择器查找链接
        for a in soup.select(selector):
            title = a.get_text(strip=True)
            if title and filter_func(title):
                titles.append(title)
    except Exception as e:
        print(f"抓取 {url} 时出错: {e}")
    return titles


# ==================== 主程序 ====================
def main():
    print("开始抓取新闻标题，目标数量: {}".format(TARGET_COUNT))
    # 加载已有标题（防止重复）
    existing_titles = load_existing_titles(OUTPUT_FILE)
    print("已存在标题数量: {}".format(len(existing_titles)))

    all_titles = existing_titles.copy()

    # 如果已经达到目标，直接退出
    if len(all_titles) >= TARGET_COUNT:
        print("已有文件已满足 {} 条，无需抓取。".format(TARGET_COUNT))
        return

    # 遍历每个新闻源
    for source in SOURCES:
        if len(all_titles) >= TARGET_COUNT:
            break
        print("\n开始抓取 {} ...".format(source['name']))
        for seed_url in source['seed_urls']:
            if len(all_titles) >= TARGET_COUNT:
                break
            print("  抓取页面: {}".format(seed_url))
            titles = fetch_titles_from_url(seed_url, source['selector'], source['filter'])
            new_count = 0
            for t in titles:
                if t not in all_titles:
                    all_titles.add(t)
                    new_count += 1
                if len(all_titles) >= TARGET_COUNT:
                    break
            print("    本页新增 {} 条，累计 {} 条".format(new_count, len(all_titles)))
            # 每次请求后等待，礼貌抓取
            time.sleep(REQUEST_DELAY + random.uniform(0, 1))

        # 每完成一个源，保存一次（避免丢失）
        save_titles(OUTPUT_FILE, all_titles - existing_titles, mode='a')
        existing_titles = all_titles.copy()
        print("{} 完成，已保存。".format(source['name']))

    # 最终去重保存（但前面已经增量保存了）
    if len(all_titles) >= TARGET_COUNT:
        print("\n恭喜！已收集 {} 条标题，达到目标。".format(len(all_titles)))
    else:
        print("\n已收集 {} 条标题，未达到目标 {}。可增加更多新闻源或调整页面。".format(len(all_titles), TARGET_COUNT))


if __name__ == "__main__":
    main()