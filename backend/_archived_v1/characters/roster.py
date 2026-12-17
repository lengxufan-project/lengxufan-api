"""角色名册 - 集中管理宿舍成员和特殊关系，消除硬编码"""
# 307 室全体成员（按床位或常用顺序）
DORM_MEMBERS = [
    "冷旭帆",
    "黄景云",
    "叶清辞",
    "向云舟",
    "冉昭然",
    "陆华望",
    "秦狐戏",
    "陆华希",
]

# 特殊角色标识（键为角色 char_id，与 CharacterRegistry 注册键一致）
SPECIAL_NAMES = {
    "lengxufan": {"anchor": "陆华望", "alias": ["望仔", "阿冷"]},
    "yeqingci": {"anchor": "黄景云", "alias": ["阿辞"]},
}

# 默认室友活动描述（临时占位，后续可移入世界状态）
DEFAULT_ACTIVITIES = {
    "向云舟": "蹲在地上修一盏台灯，镊子尖正对着一颗松动的螺丝",
    "冉昭然": "坐在他旁边，手里拿着一张对折了三次的纸条",
    "黄景云": "趴在床上打电话，用粤语说了一句什么",
    "叶清辞": "坐在书桌前发呆，手表摘下来放在桌面上，秒针一下一下地走",
    "陆华望": "坐在窗台上，一条腿屈着，另一条腿垂下来",
    "秦狐戏": "在上铺嚼口香糖，齿间碾了一下",
    "陆华希": "靠在床头，书翻到一半",
}

def get_anchor_name(char_id):
    """获取指定角色的锚点角色名（如果存在）"""
    return SPECIAL_NAMES.get(char_id, {}).get("anchor")

def get_anchor_aliases(char_id):
    """获取指定角色锚点的别名列表"""
    return SPECIAL_NAMES.get(char_id, {}).get("alias", [])