"""树形结构（部门/菜单）遍历与查找辅助。

若依 /system/dept/list 返回 data 为树形（含 children），
/system/menu/list 返回 data 为扁平列表（children 为空）。
统一先展平成普通列表再查找，兼容两种形态。
"""


def walk(nodes):
    """递归把树形节点（含 children）展开成普通列表。"""
    result = []
    for node in nodes or []:
        result.append(node)
        result.extend(walk(node.get("children")))
    return result


def find_by(nodes, key, value):
    """在（可能树形的）节点列表中按字段值精确查找，返回节点或 None。"""
    for node in walk(nodes):
        if node.get(key) == value:
            return node
    return None


def exists(nodes, key, value):
    """判断（可能树形的）节点列表中是否存在指定字段值的节点。"""
    return find_by(nodes, key, value) is not None
