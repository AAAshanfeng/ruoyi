"""部门管理接口封装（/system/dept）。"""


class DeptApi:

    PATH = "/system/dept"

    def __init__(self, client):
        self.c = client

    def list(self, params=None, **kw):
        return self.c.get(f"{self.PATH}/list", params=params, **kw)

    def get(self, dept_id, **kw):
        return self.c.get(f"{self.PATH}/{dept_id}", **kw)

    def add(self, payload, **kw):
        return self.c.post(self.PATH, json=payload, **kw)

    def edit(self, payload, **kw):
        return self.c.put(self.PATH, json=payload, **kw)

    def delete(self, dept_id, **kw):
        return self.c.delete(f"{self.PATH}/{dept_id}", **kw)

    def treeselect(self, **kw):
        return self.c.get(f"{self.PATH}/treeselect", **kw)
