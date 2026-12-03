"""字典管理接口封装（/system/dict/type 与 /system/dict/data）。"""


class DictApi:

    TYPE = "/system/dict/type"
    DATA = "/system/dict/data"

    def __init__(self, client):
        self.c = client

    # ---- 字典类型 ----
    def type_list(self, params=None, **kw):
        return self.c.get(f"{self.TYPE}/list", params=params, **kw)

    def type_get(self, dict_id, **kw):
        return self.c.get(f"{self.TYPE}/{dict_id}", **kw)

    def type_add(self, payload, **kw):
        return self.c.post(self.TYPE, json=payload, **kw)

    def type_edit(self, payload, **kw):
        return self.c.put(self.TYPE, json=payload, **kw)

    def type_delete(self, dict_id, **kw):
        return self.c.delete(f"{self.TYPE}/{dict_id}", **kw)

    # ---- 字典数据 ----
    def data_list(self, params=None, **kw):
        return self.c.get(f"{self.DATA}/list", params=params, **kw)

    def data_get(self, dict_code, **kw):
        return self.c.get(f"{self.DATA}/{dict_code}", **kw)

    def data_add(self, payload, **kw):
        return self.c.post(self.DATA, json=payload, **kw)

    def data_edit(self, payload, **kw):
        return self.c.put(self.DATA, json=payload, **kw)

    def data_delete(self, dict_code, **kw):
        return self.c.delete(f"{self.DATA}/{dict_code}", **kw)
