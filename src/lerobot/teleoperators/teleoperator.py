
import abc
import builtins
from pathlib import Path
from typing import Any

import draccus

from lerobot.motors.motors_bus import MotorCalibration
from lerobot.utils.constants import HF_LEROBOT_CALIBRATION, TELEOPERATORS

from .config import TeleoperatorConfig


class Teleoperator(abc.ABC):
    """
    所有兼容 LeRobot 的遥操作设备（主臂/控制器）的抽象基类。

    该类为与物理遥操作设备的交互提供了标准化接口。
    子类必须实现所有的抽象方法和属性才能被使用。

    属性:
        config_class (RobotConfig): 该遥操作器预期的配置类。
        name (str): 用于标识该遥操作器类型的唯一名称（例如 "so101_leader"）。
    """

    # 必须在所有子类中设置这些属性
    config_class: builtins.type[TeleoperatorConfig]
    name: str

    def __init__(self, config: TeleoperatorConfig):
        self.id = config.id
        
        # 确定校准文件的存储目录
        # 如果配置中指定了路径则使用之，否则使用默认的 Hugging Face 缓存目录
        self.calibration_dir = (
            config.calibration_dir
            if config.calibration_dir
            else HF_LEROBOT_CALIBRATION / TELEOPERATORS / self.name
        )
        # 创建目录（如果不存在）
        self.calibration_dir.mkdir(parents=True, exist_ok=True)
        
        # 设置校准文件的具体路径（文件名通常为 id.json）
        self.calibration_fpath = self.calibration_dir / f"{self.id}.json"
        
        # 初始化校准字典
        self.calibration: dict[str, MotorCalibration] = {}
        
        # 如果校准文件已存在，则自动加载
        if self.calibration_fpath.is_file():
            self._load_calibration()

    def __str__(self) -> str:
        return f"{self.id} {self.__class__.__name__}"

    @property
    @abc.abstractmethod
    def action_features(self) -> dict:
        """
        描述遥操作器产生的动作结构和类型的字典。
        
        其结构（Key）应与 :pymeth:`get_action` 返回的结构相匹配。
        字典的值应该是数据的类型，如果是简单值（例如单个关节的目标位置/速度），通常为 `float`。

        注意：无论机器人是否已连接，都应该能够调用此属性。
        """
        pass

    @property
    @abc.abstractmethod
    def feedback_features(self) -> dict:
        """
        描述机器人预期的反馈动作结构和类型的字典。
        
        其结构（Key）应与传递给 :pymeth:`send_feedback` 的结构相匹配。
        这通常用于力反馈或触觉反馈。

        注意：无论机器人是否已连接，都应该能够调用此属性。
        """
        pass

    @property
    @abc.abstractmethod
    def is_connected(self) -> bool:
        """
        当前遥操作器是否已连接。
        如果为 `False`，调用 :pymeth:`get_action` 或 :pymeth:`send_feedback` 应该引发错误。
        """
        pass

    @abc.abstractmethod
    def connect(self, calibrate: bool = True) -> None:
        """
        建立与遥操作器的通信。

        参数:
            calibrate (bool): 如果为 True，且设备未校准或需要校准（依赖于硬件），
                             则在连接后自动校准遥操作器。
        """
        pass

    @property
    @abc.abstractmethod
    def is_calibrated(self) -> bool:
        """
        遥操作器当前是否已校准。
        如果不适用（即不需要校准的设备），应始终返回 `True`。
        """
        pass

    @abc.abstractmethod
    def calibrate(self) -> None:
        """
        校准遥操作器（如适用）。如果不适用，这应该是一个空操作（pass）。

        此方法应收集任何必要的数据（例如电机偏移量）并相应地更新 :pyattr:`calibration` 字典。
        """
        pass

    def _load_calibration(self, fpath: Path | None = None) -> None:
        """
        从指定文件加载校准数据的辅助方法。

        参数:
            fpath (Path | None): 校准文件的可选路径。默认为 `self.calibration_fpath`。
        """
        fpath = self.calibration_fpath if fpath is None else fpath
        # 使用 draccus 库读取 JSON 格式的校准数据
        with open(fpath) as f, draccus.config_type("json"):
            self.calibration = draccus.load(dict[str, MotorCalibration], f)

    def _save_calibration(self, fpath: Path | None = None) -> None:
        """
        将校准数据保存到指定文件的辅助方法。

        参数:
            fpath (Path | None): 保存校准文件的可选路径。默认为 `self.calibration_fpath`。
        """
        fpath = self.calibration_fpath if fpath is None else fpath
        # 使用 draccus 库将校准数据写入 JSON 文件
        with open(fpath, "w") as f, draccus.config_type("json"):
            draccus.dump(self.calibration, f, indent=4)

    @abc.abstractmethod
    def configure(self) -> None:
        """
        应用任何一次性或运行时的配置到遥操作器。
        这可能包括设置电机参数（如PID）、控制模式或初始状态。
        """
        pass

    @abc.abstractmethod
    def get_action(self) -> dict[str, Any]:
        """
        从遥操作器获取当前动作（通常是读取关节位置）。

        返回:
            dict[str, Any]: 代表遥操作器当前动作的扁平字典。
            其结构应与 :pymeth:`action_features` 匹配。
        """
        pass

    @abc.abstractmethod
    def send_feedback(self, feedback: dict[str, Any]) -> None:
        """
        发送反馈动作指令给遥操作器（例如力反馈）。

        参数:
            feedback (dict[str, Any]): 代表所需反馈的字典。
            其结构应与 :pymeth:`feedback_features` 匹配。

        返回:
            dict[str, Any]: 实际发送给电机的动作，可能会经过裁剪或修改（例如受速度安全限制）。
        """
        pass

    @abc.abstractmethod
    def disconnect(self) -> None:
        """断开与遥操作器的连接并执行任何必要的清理工作。"""
        pass