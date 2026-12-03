"""菜单管理接口封装（/system/menu）。"""


class MenuApi:

    PATH = "/system/menu"

    def __init__(self, client):
        self.c = client

    def list(self, params=None, **kw):
        return self.c.get(f"{self.PATH}/list", params=params, **kw)

    def get(self, menu_id, **kw):
        return self.c.get(f"{self.PATH}/{menu_id}", **kw)

    def add(self, payload, **kw):
        return self.c.post(self.PATH, json=payload, **kw)

    def edit(self, payload, **kw):
        return self.c.put(self.PATH, json=payload, **kw)

    def delete(self, menu_id, **kw):
        return self.c.delete(f"{self.PATH}/{menu_id}", **kw)

    def treeselect(self, **kw):
        return self.c.get(f"{self.PATH}/treeselect", **kw)

    def role_menu_treeselect(self, role_id, **kw):
        return self.c.get(f"{self.PATH}/roleMenuTreeselect/{role_id}", **kw)
