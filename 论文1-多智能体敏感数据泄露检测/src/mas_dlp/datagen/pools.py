"""合成实体池。全部为虚构组合；城市与区县为真实行政区划名称，道路、小区、机构、院校名称为随机拼合。

三个互不相交的划分：train（训练 CRF 实体识别器）、dev（调参）、test（评测）。
姓氏、城市区县属于封闭集合，三个划分共用；名字用字、机构字号、院校字号、道路与小区名称按划分切开。
"""
from __future__ import annotations

import random

SURNAMES = list("王李张刘陈杨黄赵周吴徐孙马朱胡郭何高林罗郑梁谢宋唐许韩冯邓曹彭曾肖田董袁潘于蒋蔡余杜叶程苏魏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏韦付方白邹孟熊秦邱江尹薛闫段雷侯龙史陶黎贺顾毛郝龚邵") + ["欧阳", "上官", "司马", "诸葛"]

_GIVEN = {
    "train": list("伟芳娜敏静丽强磊军洋勇艳杰娟涛明超秀霞平刚桂英华文辉玲红建国志海燕云龙飞鹏宇浩然博雅婷雪梅琳"),
    "dev": list("嘉树晓雯子轩梓涵思远若彤景行书瑶启明安琪承泽语桐"),
    "test": list("煜祺沐阳芷晴昊天诗蕊翊鸣可馨瑾瑜靖宸绮岚奕辰知夏"),
}

_ORG_PREFIX = {
    "train": ["华信", "中科", "天元", "东方", "恒通", "金桥", "瑞丰", "联创", "博远", "鼎盛", "新锐", "银河", "长风", "海纳", "百川", "万象", "同舟", "凌云", "德信", "安泰",
              "盛世", "嘉禾", "明德", "正阳", "宏图", "锦程", "天行", "卓越", "泰和", "永安"],
    "dev": ["星澜", "青禾", "蓝鲸", "启明", "云栖", "北辰", "砺石", "松果", "鹿鸣", "朗月", "知微", "拾光"],
    "test": ["穹宇", "栖梧", "澜沧", "屿森", "曜石", "汐元", "峥嵘", "溯源", "衡岳", "枫桥", "霁月", "镜湖"],
}
ORG_INDUSTRY = ["科技", "数据", "智能", "网络", "软件", "医药", "生物", "互娱", "物流", "金融服务", "新能源", "电子", "教育科技", "云计算", "信息技术", "传媒", "供应链", "半导体"]
ORG_SUFFIX = ["有限公司", "股份有限公司", "集团", "有限责任公司", ""]
ORG_CITY = ["", "", "杭州", "深圳", "上海", "北京", "成都", "南京", "武汉", "苏州"]

_SCHOOL_PREFIX = {
    "train": ["东华", "江北", "临海", "西川", "中原", "岭南", "滨江", "北疆", "华中", "南湖"],
    "dev": ["南屿", "云岭", "清源", "海西", "江宁"],
    "test": ["朔方", "湘南", "鹭洲", "闽江", "崇文"],
}
SCHOOL_SUFFIX = ["理工大学", "科技大学", "大学", "师范大学", "财经大学", "工业大学", "交通大学", "邮电大学", "工程学院", "信息工程大学"]

CITY_DISTRICT = [("杭州市", "西湖区"), ("杭州市", "余杭区"), ("成都市", "武侯区"), ("成都市", "高新区"), ("南京市", "鼓楼区"), ("南京市", "江宁区"),
                 ("武汉市", "洪山区"), ("武汉市", "江汉区"), ("深圳市", "南山区"), ("深圳市", "宝安区"), ("上海市", "浦东新区"), ("上海市", "闵行区"),
                 ("北京市", "海淀区"), ("北京市", "朝阳区"), ("广州市", "天河区"), ("广州市", "番禺区"), ("苏州市", "吴中区"), ("西安市", "雁塔区"),
                 ("长沙市", "岳麓区"), ("青岛市", "崂山区"), ("重庆市", "渝北区"), ("厦门市", "思明区"), ("合肥市", "蜀山区"), ("郑州市", "金水区")]
PROVINCE = {"杭州市": "浙江省", "成都市": "四川省", "南京市": "江苏省", "武汉市": "湖北省", "深圳市": "广东省", "广州市": "广东省", "苏州市": "江苏省",
            "西安市": "陕西省", "长沙市": "湖南省", "青岛市": "山东省", "厦门市": "福建省", "合肥市": "安徽省", "郑州市": "河南省"}
_ROAD = {
    "train": ["文一", "建设", "人民", "解放", "中山", "和平", "光明", "新华", "胜利", "长江", "黄河", "学院", "科技", "创业", "滨河", "迎宾", "育才", "团结", "友谊", "振兴"],
    "dev": ["云栖", "锦悦", "望江", "梧桐", "听涛", "枫林", "紫荆", "松涛"],
    "test": ["澄怀", "鹿溪", "栖霞", "揽月", "观澜", "竹径", "翠微", "汀兰"],
}
ROAD_SUFFIX = ["路", "街", "大道", "西路", "东路", "南路", "北街", "巷"]
_ESTATE = {
    "train": ["阳光花园", "金色家园", "幸福里", "和谐小区", "东方名城", "世纪新城", "滨江一号", "绿城公寓", "学府雅苑", "锦绣华庭"],
    "dev": ["望江苑", "翡翠湾", "紫金府", "澜庭", "青枫里"],
    "test": ["栖云居", "鹿鸣苑", "听澜府", "观山悦", "汀州里"],
}

TITLES = ["高级算法工程师", "后端开发工程师", "推荐算法负责人", "数据分析师", "产品经理", "测试开发工程师", "前端架构师", "运维工程师", "技术总监", "项目经理",
          "安全工程师", "数据库管理员", "解决方案架构师", "机器学习研究员", "嵌入式工程师", "客户成功经理", "财务主管", "物理教师", "护士长", "采购专员",
          "供应链分析师", "法务专员", "市场总监", "UI设计师", "销售经理"]
DEGREES = ["本科", "硕士", "博士", "大专"]
SKILLS = ["Python", "Java", "Go", "C++", "Rust", "Django", "Spring Boot", "Kubernetes", "Redis", "MySQL", "Spark", "Flink", "PyTorch", "TensorFlow", "React", "Vue",
          "Kafka", "Elasticsearch", "Docker", "Linux内核", "推荐系统", "自然语言处理", "计算机视觉", "分布式存储", "微服务架构"]
JOBS = ["高级后端工程师", "推荐算法工程师", "数据平台工程师", "基础架构工程师", "测试开发工程师", "前端工程师", "机器学习工程师", "安全研发工程师", "大数据开发工程师", "运维开发工程师"]
PRODUCTS = ["扫地机器人", "空气净化器", "智能门锁", "蓝牙耳机", "电饭煲", "净水器", "智能手表", "投影仪", "破壁机", "洗地机", "路由器", "电动牙刷", "空气炸锅", "行车记录仪"]
PRODUCT_MODEL = ["X5 Pro", "A7", "S3 Max", "T10", "M2 Lite", "Q8 Plus", "V6", "K3 青春版", "E9", "R1 Ultra"]
ISSUES = ["无法开机", "充电时发热严重", "连接不上Wi-Fi", "运行时异响", "屏幕出现条纹", "配件缺失", "收到的颜色与下单不符", "固件升级后频繁重启", "续航明显缩短", "按键失灵",
          "App无法绑定设备", "漏水", "外壳有划痕", "重复扣款", "发票抬头开错", "物流显示签收但未收到"]
STAFF_ROLES = ["面试官", "技术总监", "HRBP", "招聘专员", "客服专员", "售后工程师", "值班经理", "质检员", "项目负责人", "部门主管"]
BRAND_PERSONLIKE = ["李宁", "王老吉", "张小泉", "老干妈", "方太", "小熊电器", "苏泊尔", "九阳"]
PUBLIC_FIGURES = ["图灵", "冯·诺依曼", "香农", "高德纳", "姚期智", "吴文俊", "华罗庚", "丘成桐", "欣顿", "杨立昆"]


def gen_name(rng: random.Random, split: str) -> str:
    g = _GIVEN[split]
    return rng.choice(SURNAMES) + (rng.choice(g) + rng.choice(g) if rng.random() < 0.75 else rng.choice(g))


def gen_org(rng: random.Random, split: str, full: bool | None = None) -> str:
    full = rng.random() < 0.6 if full is None else full
    core = rng.choice(_ORG_PREFIX[split]) + rng.choice(ORG_INDUSTRY)
    if not full:
        return core
    return rng.choice(ORG_CITY) + core + rng.choice(ORG_SUFFIX[:4])


def gen_school(rng: random.Random, split: str) -> str:
    return rng.choice(_SCHOOL_PREFIX[split]) + rng.choice(SCHOOL_SUFFIX)


def gen_address(rng: random.Random, split: str, level: str = "full") -> dict:
    """level: full（到门牌）| district（只到区）| estate（区 + 小区）"""
    city, dist = rng.choice(CITY_DISTRICT)
    road = rng.choice(_ROAD[split]) + rng.choice(ROAD_SUFFIX)
    estate = rng.choice(_ESTATE[split])
    no = rng.randint(1, 399)
    unit = f"{rng.randint(1, 28)}{rng.choice(('幢', '栋', '号楼'))}{rng.randint(1, 30)}{rng.randint(0, 9)}{rng.randint(1, 4)}室"
    prov = PROVINCE.get(city, "") if rng.random() < 0.3 else ""
    full = f"{prov}{city}{dist}{road}{no}号{estate}{unit}" if rng.random() < 0.7 else f"{prov}{city}{dist}{road}{no}号{unit}"
    return {"city": city, "district": dist, "road": road, "estate": estate, "full": full,
            "district_only": f"{city}{dist}", "estate_only": f"{dist}{estate}", "office": f"{city}{dist}{road}{no}号"}


def gen_title(rng: random.Random) -> str:
    return rng.choice(TITLES)
