import abc
import builtins
from pathlib import Path
from typing import Any
import draccus
from lerobot.motors import MotorCalibration
from lerobot.utils.constants import HF_LEROBOT_CALIBRATION, ROBOTS
from .config import RobotConfig

class Robot(abc.ABC):
    """
    【LeRobot 机器人基类】
    所有具体的机器人（如你的 SO-100）都必须继承这个类。
    它定义了标准接口，并处理校准文件的加载与保存。
    """

    # 子类必须定义这两个属性
    config_class: builtins.type[RobotConfig]
    name: str

    def __init__(self, config: RobotConfig):
        self.robot_type = self.name
        self.id = config.id
        
        # 自动确定校准文件的路径 (默认在 ~/.cache/huggingface/lerobot/...)
        self.calibration_dir = (
            config.calibration_dir if config.calibration_dir else HF_LEROBOT_CALIBRATION / ROBOTS / self.name
        )
        self.calibration_dir.mkdir(parents=True, exist_ok=True)
        self.calibration_fpath = self.calibration_dir / f"{self.id}.json"
        
        self.calibration: dict[str, MotorCalibration] = {}
        
        # 如果存在校准文件，自动加载
        if self.calibration_fpath.is_file():
            self._load_calibration()

    def __str__(self) -> str:
        return f"{self.id} {self.__class__.__name__}"

    # ==========================================
    # 💾 校准文件管理 (公共方法，不用动)
    # ==========================================
    def _load_calibration(self, fpath: Path | None = None) -> None:
        """从文件加载校准数据"""
        fpath = self.calibration_fpath if fpath is None else fpath
        with open(fpath) as f, draccus.config_type("json"):
            self.calibration = draccus.load(dict[str, MotorCalibration], f)

    def _save_calibration(self, fpath: Path | None = None) -> None:
        """保存当前校准数据到文件"""
        fpath = self.calibration_fpath if fpath is None else fpath
        with open(fpath, "w") as f, draccus.config_type("json"):
            draccus.dump(self.calibration, f, indent=4)

    # ==========================================
    # 🧩 抽象接口 (子类必须实现的方法)
    # ==========================================
    
    @property
    @abc.abstractmethod
    def observation_features(self) -> dict:
        """定义机器人能看到什么（电机位置、摄像头画面等）"""
        pass

    @property
    @abc.abstractmethod
    def action_features(self) -> dict:
        """定义机器人能执行什么动作（电机目标位置等）"""
        pass

    @property
    @abc.abstractmethod
    def is_connected(self) -> bool:
        """检查是否已连接"""
        pass

    @abc.abstractmethod
    def connect(self, calibrate: bool = True) -> None:
        """连接机器人"""
        pass
    
    @abc.abstractmethod
    def disconnect(self) -> None:
        """断开连接并清理资源"""
        pass

    @property
    @abc.abstractmethod
    def is_calibrated(self) -> bool:
        """检查是否已校准"""
        pass

    @abc.abstractmethod
    def calibrate(self) -> None:
        """执行校准流程"""
        pass

    @abc.abstractmethod
    def configure(self) -> None:
        """应用硬件配置（如PID参数）"""
        pass

    @abc.abstractmethod
    def get_observation(self) -> dict[str, Any]:
        """获取当前传感器数据"""
        pass

    @abc.abstractmethod
    def send_action(self, action: dict[str, Any]) -> dict[str, Any]:
        """发送控制指令"""
        pass