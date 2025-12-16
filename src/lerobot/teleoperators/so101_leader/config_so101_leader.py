
from dataclasses import dataclass

from ..config import TeleoperatorConfig


# 将此类注册为 "so101_leader" 类型的子类，以便通过配置系统自动加载
@TeleoperatorConfig.register_subclass("so101_leader")
@dataclass
class SO101LeaderConfig(TeleoperatorConfig):
    # 连接机械臂的串行端口（例如 Windows 下是 "COMx"，Linux 下是 "/dev/ttyUSBx"）
    port: str

    # 是否使用角度（度）而不是弧度作为单位，默认为 False（使用弧度）
    use_degrees: bool = False