import abc
from dataclasses import dataclass
from pathlib import Path

import draccus


@dataclass(kw_only=True)
class RobotConfig(draccus.ChoiceRegistry, abc.ABC):
    # 用于区分同一型号下的不同机器人个体（ID）
    id: str | None = None
    # 用于存放校准文件的目录路径
    calibration_dir: Path | None = None

    def __post_init__(self):
        """
        初始化后的校验逻辑：
        如果配置中包含相机（cameras），则必须确保每个相机的
        width（宽）、height（高）和 fps（帧率）都已指定。
        """
        if hasattr(self, "cameras") and self.cameras:
            for _, config in self.cameras.items():
                for attr in ["width", "height", "fps"]:
                    if getattr(config, attr) is None:
                        raise ValueError(
                            f"若要在机器人上启用相机，必须指定参数 '{attr}'。"
                        )

    @property
    def type(self) -> str:
        # 获取当前类的注册名称（通常用于配置文件中的类型选择）
        return self.get_choice_name(self.__class__)