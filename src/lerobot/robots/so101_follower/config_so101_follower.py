from dataclasses import dataclass, field
from lerobot.cameras import CameraConfig
from ..config import RobotConfig

@RobotConfig.register_subclass("so101_follower")
@dataclass
class SO101FollowerConfig(RobotConfig):
    """
    SO-101 从臂的配置类
    定义了连接机械臂所需的所有参数。
    """

    # 1. 基础连接参数
    # 机械臂连接的串口号 (例如 "COM7" 或 "/dev/ttyUSB0")
    port: str

    # 2. 安全设置
    # 断开连接时是否让电机“泄力”（变软）。
    # True: 手臂会软掉落下（注意保护）；False: 保持僵硬。
    disable_torque_on_disconnect: bool = True

    # 限制单次指令的最大移动幅度（安全限制）。
    # 防止代码出错导致机械臂瞬间飞出去。设置为 None 表示不限制。
    max_relative_target: float | dict[str, float] | None = None

    # 3. 硬件扩展
    # 摄像头配置字典（如果没有摄像头，默认为空字典）
    cameras: dict[str, CameraConfig] = field(default_factory=dict)

    # 4. 数据格式
    # True: 使用角度 (0-360)；False: 使用归一化数值 (-100 到 100)。
    # 推荐 False，兼容 LeRobot 的 AI 训练格式。
    use_degrees: bool = False