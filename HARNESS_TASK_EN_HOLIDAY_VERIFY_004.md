# EN-HOLIDAY-VERIFY-004：0.6秒版本冻结机械复核

归属二代，用户代转。只执行一次；不接续或重跑001。Codex已本机预演通过，但不是Harness回执。

## 冻结输入

english/FROZEN_EN_HOLIDAY_004.json：156文件，清单SHA256为
bcfe11051435fcbdb6dd281830989a4807d223785c2fb5a246a61bed94e5ab70。

用户明确把长按由1000ms改为600ms；新测试检查599/600/601ms。旧003及旧1000ms测试保存，不修改旧期望冒充当前成绩。

## 唯一允许写目录

C:\AITOY_NEW\Second_Generation\harness\en-holiday-verify-004

不得写源码、english、transition、旧Harness输出或根状态。不得修改模型、期望、统计；不装依赖、构建、联网、打开GUI/音频设备/串口、烧录或删文件。禁止自行修失败、增加测试、替换引擎或选别的输出目录。

## 唯一命令

工作目录C:\AITOY_NEW\Second_Generation：

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe' -B -X utf8 'C:\AITOY_NEW\Second_Generation\english\verify_en_holiday_004.py' --output-dir 'C:\AITOY_NEW\Second_Generation\harness\en-holiday-verify-004'
```

先只读核清单SHA，缺失/不符即停止。输出目录必须不存在；已有DONE则只报告已存在，不覆盖或重跑。脚本核156输入前后SHA，运行600ms检查、002提示回归、版本化核心回归及隔离真实nano后台流程，输出DONE及日志。记录实际退出码，任何失败保留原状停止。

## 回执

报告DONE状态/退出码、四命令退出码、输入前后差异、各检查组数字、实际模型/DLL身份。源码未改、没有GUI/麦克风/声卡、听审/真人/S3/实卡未验证必须单列。计时夹具与静音真实nano不代替实际鼠标手感或可听停止验收。完成后停止等待Codex独立审核，不发送消息给其他会话、不开始下一批。
