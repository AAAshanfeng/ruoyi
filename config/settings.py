"""加载环境配置，供全局使用。

优先级（后者覆盖前者）：
  1) config/config.yaml（本地真实配置，已被 .gitignore 忽略，不入库）
  2) config/config.example.yaml（当 config.yaml 不存在时的模板回退，便于全新克隆可运行）
  3) 环境变量（RUOYI_BASE_URL / RUOYI_USERNAME / RUOYI_PASSWORD / RUOYI_REDIS_* 等）

真实账号密码不写入仓库：可通过本地 config.yaml 或环境变量提供。
"""
import copy
import os

import yaml

_HERE = os.path.dirname(__file__)
_CONFIG_PATH = os.path.join(_HERE, "config.yaml")
_EXAMPLE_PATH = os.path.join(_HERE, "config.example.yaml")

# 环境变量 -> 配置项映射（路径, 类型转换）
_ENV_OVERRIDES = {
    "RUOYI_BASE_URL": (("env", "base_url"), str),
    "RUOYI_TIMEOUT": (("env", "timeout"), int),
    "RUOYI_USERNAME": (("auth", "username"), str),
    "RUOYI_PASSWORD": (("auth", "password"), str),
    "RUOYI_REDIS_HOST": (("redis", "host"), str),
    "RUOYI_REDIS_PORT": (("redis", "port"), int),
    "RUOYI_REDIS_DB": (("redis", "db"), int),
    "RUOYI_REDIS_PASSWORD": (("redis", "password"), str),
}


def _read_yaml(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _apply_env(config):
    for env_key, (path, cast) in _ENV_OVERRIDES.items():
        val = os.environ.get(env_key)
        if val is None or val == "":
            continue
        node = config
        for k in path[:-1]:
            node = node.setdefault(k, {})
        try:
            node[path[-1]] = cast(val)
        except (TypeError, ValueError):
            node[path[-1]] = val  # 转换失败保留原始字符串
    return config


def load_config():
    if os.path.exists(_CONFIG_PATH):
        config = _read_yaml(_CONFIG_PATH)
    elif os.path.exists(_EXAMPLE_PATH):
        config = _read_yaml(_EXAMPLE_PATH)
    else:
        config = {}
    return _apply_env(copy.deepcopy(config))


# 单例配置对象
CONFIG = load_config()
