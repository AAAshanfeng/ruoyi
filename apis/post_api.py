"""岗位管理接口封装（/system/post）。"""


class PostApi:

    PATH = "/system/post"

    def __init__(self, client):
        self.c = client

    def list(self, params=None, **kw):
        return self.c.get(f"{self.PATH}/list", params=params, **kw)

    def get(self, post_id, **kw):
        return self.c.get(f"{self.PATH}/{post_id}", **kw)

    def add(self, payload, **kw):
        return self.c.post(self.PATH, json=payload, **kw)

    def edit(self, payload, **kw):
        return self.c.put(self.PATH, json=payload, **kw)

    def delete(self, post_id, **kw):
        return self.c.delete(f"{self.PATH}/{post_id}", **kw)
