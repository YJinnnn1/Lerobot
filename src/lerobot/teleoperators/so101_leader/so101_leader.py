import logging
import time

from lerobot.motors import Motor, MotorCalibration, MotorNormMode
from lerobot.motors.feetech import (
    FeetechMotorsBus,
    OperatingMode,
)
from lerobot.utils.errors import DeviceAlreadyConnectedError, DeviceNotConnectedError

from ..teleoperator import Teleoperator
from .config_so101_leader import SO101LeaderConfig

logger = logging.getLogger(__name__)


class SO101Leader(Teleoperator):
    """
    由 TheRobotStudio 和 Hugging Face 设计的 SO-101 主臂（Leader Arm）。
    """

    config_class = SO101LeaderConfig
    name = "so101_leader"

    def __init__(self, config: SO101LeaderConfig):
        super().__init__(config)
        self.config = config
        
        # 确定电机的数据规范模式：如果配置为使用角度，则用 DEGREES；否则映射到 -100 到 100 的范围
        norm_mode_body = MotorNormMode.DEGREES if config.use_degrees else MotorNormMode.RANGE_M100_100
        
        # 初始化飞特（Feetech）总线，定义所有关节电机
        # ID 1-6 对应机械臂从底座到夹爪的顺序
        self.bus = FeetechMotorsBus(
            port=self.config.port,
            motors={
                "shoulder_pan": Motor(1, "sts3215", norm_mode_body),  # 肩部旋转
                "shoulder_lift": Motor(2, "sts3215", norm_mode_body), # 肩部升降
                "elbow_flex": Motor(3, "sts3215", norm_mode_body),    # 肘部弯曲
                "wrist_flex": Motor(4, "sts3215", norm_mode_body),    # 腕部弯曲
                "wrist_roll": Motor(5, "sts3215", norm_mode_body),    # 腕部旋转
                "gripper": Motor(6, "sts3215", MotorNormMode.RANGE_0_100), # 夹爪 (0-100)
            },
            calibration=self.calibration,
        )

    @property
    def action_features(self) -> dict[str, type]:
        # 定义主臂输出的数据格式：所有电机的当前位置
        return {f"{motor}.pos": float for motor in self.bus.motors}

    @property
    def feedback_features(self) -> dict[str, type]:
        # 主臂通常不接收反馈（除非有力反馈功能），这里为空
        return {}

    @property
    def is_connected(self) -> bool:
        return self.bus.is_connected

    def connect(self, calibrate: bool = True) -> None:
        if self.is_connected:
            raise DeviceAlreadyConnectedError(f"{self} 已经连接了")

        self.bus.connect()
        
        # 如果尚未校准且允许校准，则执行校准流程
        if not self.is_calibrated and calibrate:
            logger.info(
                "电机内部的校准值与校准文件不匹配，或者未找到校准文件。"
            )
            self.calibrate()

        self.configure()
        logger.info(f"{self} 已连接。")

    @property
    def is_calibrated(self) -> bool:
        return self.bus.is_calibrated

    def calibrate(self) -> None:
        if self.calibration:
            # 校准文件已存在，询问用户是使用它还是重新校准
            user_input = input(
                f"按 [ENTER] 使用与 ID {self.id} 关联的现有校准文件，或者输入 'c' 并按 [ENTER] 重新运行校准： "
            )
            if user_input.strip().lower() != "c":
                logger.info(f"正在将与 ID {self.id} 关联的校准文件写入电机...")
                self.bus.write_calibration(self.calibration)
                return

        logger.info(f"\n正在运行 {self} 的校准程序")
        self.bus.disable_torque() # 关闭力矩，方便手掰
        
        # 将所有电机设置为位置模式（Position Mode）以便读取角度
        for motor in self.bus.motors:
            self.bus.write("Operating_Mode", motor, OperatingMode.POSITION.value)

        input(f"请将 {self} 移动到其运动范围的中间位置（中位），然后按 [ENTER]...")
        # 记录当前位置作为零点偏移量
        homing_offsets = self.bus.set_half_turn_homings()

        print(
            "请依次将所有关节移动到其完整的运动范围内（从最小到最大）。\n"
            "正在记录位置范围。完成后按 [ENTER] 停止..."
        )
        # 记录运动范围的最小值和最大值
        range_mins, range_maxes = self.bus.record_ranges_of_motion()

        # 构建校准数据字典
        self.calibration = {}
        for motor, m in self.bus.motors.items():
            self.calibration[motor] = MotorCalibration(
                id=m.id,
                drive_mode=0,
                homing_offset=homing_offsets[motor],
                range_min=range_mins[motor],
                range_max=range_maxes[motor],
            )

        # 写入并保存校准数据
        self.bus.write_calibration(self.calibration)
        self._save_calibration()
        print(f"校准数据已保存至 {self.calibration_fpath}")

    def configure(self) -> None:
        # 配置电机：关闭力矩，确保处于正确的工作模式
        self.bus.disable_torque()
        self.bus.configure_motors()
        for motor in self.bus.motors:
            self.bus.write("Operating_Mode", motor, OperatingMode.POSITION.value)

    def setup_motors(self) -> None:
        # 这是一个辅助工具，用于逐个设置电机 ID
        for motor in reversed(self.bus.motors):
            input(f"请只连接 '{motor}' (ID应为 {self.bus.motors[motor].id}) 的电机控制器板，然后按 [ENTER]。")
            self.bus.setup_motor(motor)
            print(f"'{motor}' 的电机 ID 已设置为 {self.bus.motors[motor].id}")

    def get_action(self) -> dict[str, float]:
        # 读取主臂当前的动作（关节位置）
        start = time.perf_counter()
        
        # 同步读取所有电机的当前位置
        action = self.bus.sync_read("Present_Position")
        
        # 格式化 Key 名称，例如 "shoulder_pan" -> "shoulder_pan.pos"
        action = {f"{motor}.pos": val for motor, val in action.items()}
        
        dt_ms = (time.perf_counter() - start) * 1e3
        logger.debug(f"{self} 读取动作耗时: {dt_ms:.1f}ms")
        return action

    def send_feedback(self, feedback: dict[str, float]) -> None:
        # TODO(rcadene, aliberts): 实现力反馈功能
        raise NotImplementedError

    def disconnect(self) -> None:
        if not self.is_connected:
            DeviceNotConnectedError(f"{self} 未连接。")

        self.bus.disconnect()
        logger.info(f"{self} 已断开连接。")