"""树形结构（部门/菜单）遍历与查找辅助。

若依 /system/dept/list 返回 data 为树形（含 children），
/system/menu/list 返回 data 为扁平列表（children 为空）。
统一用 walk 展平后再查找，兼容两种形态。
"""


def walk(nodes):
    """深度优先展平树形节点列表。"""
    for n in nodes or []:
        yield n
        yield from walk(n.get("children"))


def find_by(nodes, key, value):
    """在（可能树形的）节点列表中按字段值精确查找，返回节点或 None。"""
    for n in walk(nodes):
        if n.get(key) == value:
            return n
    return None


def exists(nodes, key, value):
    return find_by(nodes, key, value) is not None
