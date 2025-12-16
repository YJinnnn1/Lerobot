
import abc
from dataclasses import dataclass
from pathlib import Path

import draccus


# @dataclass(kw_only=True): 强制在实例化时必须使用关键字参数（例如 TeleoperatorConfig(id="left")）
# 继承 ChoiceRegistry: 配合 draccus 库使用，支持通过命令行参数自动选择配置子类
# 继承 abc.ABC: 这是一个抽象基类，不能直接实例化，必须由子类（如 SO101LeaderConfig）继承并实现
@dataclass(kw_only=True)
class TeleoperatorConfig(draccus.ChoiceRegistry, abc.ABC):
    # 允许区分同一类型的不同遥操作设备
    # 例如：如果你有两个 SO101 主臂，一个 ID 为 "left_leader"，另一个为 "right_leader"
    id: str | None = None
    
    # 存储校准文件（通常是 .json 格式）的目录路径
    # 如果不指定，通常默认存储在 .cache/calibration 目录下
    calibration_dir: Path | None = None

    @property
    def type(self) -> str:
        # 获取当前配置类在注册表中对应的名称（例如 "so101_leader"）
        # 这对于工厂模式创建实例非常重要
        return self.get_choice_name(self.__class__)