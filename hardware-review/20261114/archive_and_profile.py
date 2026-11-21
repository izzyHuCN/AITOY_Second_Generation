"""Read-only engineering evidence and draft BSP pin profile; never edits EDA source."""
import hashlib,json,shutil
from pathlib import Path
P=Path(__file__).resolve().parents[2];R=Path(__file__).resolve().parent
SOURCES=[Path('C:/Users/26922/Documents/xwechat_files/wxid_wjer1f9z7owy22_4184/msg/file/2026-11/二代_AI机芯_2026-11-14.epro2'),Path('C:/Users/26922/Desktop/3D_Board1_PCB1_2026-11-14.step'),Path('C:/Users/26922/AppData/Local/Temp/codex-clipboard-6b25483b-85c8-4169-b327-5900721de559.png'),Path('C:/Users/26922/Desktop/PCB_Board1_PCB1_2026-11-14.png')]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def put(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def main():
 (R/'inputs').mkdir(exist_ok=True);rows=[];missing=[]
 for p in SOURCES:
  q=R/'inputs'/p.name
  if not p.exists():
   missing.append({'original':str(p),'reason':'temporary attachment file existed at initial inventory but was removed before archival; message image was visible; no file hash fabricated'});continue
  if not q.exists():shutil.copy2(p,q)
  assert sha(p)==sha(q)
  rows.append({'original':str(p),'copy':q.relative_to(P).as_posix(),'bytes':p.stat().st_size,'sha256':sha(q)})
 put(R/'input-manifest.json',{'date':'2026-11-14','originals_modified':False,'files':rows,'not_archived':missing})
 pin=json.loads((R/'pin-net-table.json').read_text('utf8'));parts=json.loads((R/'components.json').read_text('utf8'));refs={x['ref']:x for x in pin};attrs={x['ref']:x for x in parts}
 # Assert actual PCB pad-net paths before publishing the software-facing numbers.
 def net(ref,name):return next(p['net'] for p in refs[ref]['pins'] if p['name']==name)
 assert net('U1','IO17')=='1303RX' and net('U1','IO18')=='1303TX'
 assert net('U2','PA2')==next(p['net'] for p in refs['R8']['pins'] if p['pin']=='2')
 assert net('U2','PA3')==next(p['net'] for p in refs['R9']['pins'] if p['pin']=='2')
 expected={'SD_D0':('IO13','R20'),'SD_D1':('IO14','R21'),'SD_D2':('IO21','R22'),'SD_D3':('IO10','R23'),'SD_CMD':('IO11','R24'),'SD_CLK':('IO12','R25')}
 for signal,(gpio,resistor) in expected.items():
  rnet={p['net'] for p in refs[resistor]['pins']};assert signal in rnet and net('U1',gpio) in rnet
 for gpio in ['IO35','IO36','IO37','IO19','IO20']:assert net('U1',gpio)==''
 profile={'schema':'aitoy-second-board-20261114-observed.v1','status':'draft_engineering_alignment_not_design_or_board_approval','hardware_tested':False,'module':{'ref':'U1','part':'ESP32-S3-WROOM-1U-N16R8','flash_mb_nominal':16,'psram_mb_nominal':8,'psram_interface':'octal','external_antenna_connector':True},'voice_chip':{'ref':'U2','part':'CI1303','flash_mb_nominal':4,'sram_kb_nominal':640,'asr_full_transcription_proven':False,'asr_tts_runtime_time_division_proven':False,'simultaneous_asr_tts_proven':False},'business_uart':{'esp_peripheral_number':None,'esp_tx_gpio':17,'esp_rx_gpio':18,'tx_path':'U1.IO17 -> 1303RX -> R9 470ohm -> U2.10 PA3/UART1_RX','rx_path':'U2.9 PA2/UART1_TX -> R8 100ohm -> 1303TX -> U1.IO18','ci_peripheral':'UART1','actual_baud':None,'actual_protocol':None,'canonical_text_encoding':'UTF-8','vendor_demo_tts_encoding':'GB2312; actual SDK must confirm'},'sd':{'ref':'CARD1','physical_bus':'SD native 4-bit wiring','clk_gpio':12,'cmd_gpio':11,'d0_gpio':13,'d1_gpio':14,'d2_gpio':21,'d3_gpio':10,'card_detect_gpio':9,'actual_card_capacity_gb':None,'target_card_budget_gb':16,'filesystem':None,'clock_hz':None,'required_format_on_mount_error':False,'cs_pin_required_for_this_4bit_bus':False},'buttons':{'gpio_by_net':{'KEY1':4,'KEY2':5,'KEY3':6,'KEY4':7,'KEY5':8,'KEY6':39},'topology':'pull-up to 3V3; external contact to GND','active_low_from_drawing':True,'logical_functions_frozen':False},'power':{'power_key_sense_gpio':15,'power_hold_gpio':16,'hold_high_from_transistor_topology':True,'timing_verified':False,'battery_adc_gpio':1,'battery_adc_source':'VIN after Q1, R38/R39 100k/100k divider','battery_percentage_calibrated':False,'usb_presence_gpio':38,'usb_presence_divider':'R50 100k/R34 150k, nominal 0.6*VBUS','charger':'U8 CN3085','battery_chemistry':None,'battery_cells_series':None,'charging_design_approved':False},'peripherals':{'led_data_gpio':47,'led_connector':'SW11:1=GND,2=DATA via R43,3=5V','led_protocol':None,'fg_gpio':48,'fg_actual_load':'LED1 indicator via R36, not a declared fuel-gauge IC'},'audio':{'mic':'MIC1 single analogue microphone into CI left channel MICPL/MICNL','speaker':'U2.HPOUT -> C34 -> R6 -> U3 FM8002A -> SW4 VO2/VO1','speaker_impedance':None,'mute_owner':'CI1303 PC4 multiplexed on AIN2 pin16, via R33/Q2 to amplifier SHUTDOWN','mute_polarity_verified':False,'s3_independent_amplifier_mute_present':False,'external_aec_reference_proven':False},'debug':{'type_c_data_connected':False,'type_c_role_from_drawing':'VBUS charging/sense, D+/D- not connected','h2_s3':{'1':'3V3','2':'GND','3':'TXD0','4':'RXD0','5':'EN','6':'BOOT'},'h1_ci':{'1':'supply input via D6 toward 5V; confirm permitted external voltage','2':'GND','3':'CI PB6 UART0_RX via R13','4':'CI PB5 UART0_TX via R12'},'connection_or_flash_instructions':False},'software_alignment':{'age_target':'6-9','first_product_language':'Chinese','database_payload':'text and indexes, not per-answer audio','python_reference_directly_deployable_to_s3':False,'bge_reference_bytes':96407485,'target_query_encoder_and_index_implementation_confirmed':False,'runtime_target':'portable bounded state/routing plus target SDK retrieval and TTS adapters; not a generative LLM requirement'}}
 profile['field_levels']={'gpio_nets_bom':'observed from supplied engineering','chip_memory':'vendor nominal specification, not a physical-unit memory test','canonical_text_encoding_target_card_budget_and_runtime_target':'software contract requirements','vendor_demo_tts_encoding':'public SDK reference, actual chosen firmware unverified','actual_baud_protocol_capacity_filesystem':'unconfirmed, null','required_format_on_mount_error':'required policy, not an already-configured firmware measurement'}
 put(R/'board-profile.observed.json',profile)
 electrical={'charger_type':'CN3085 NiMH, per manufacturer primary source; actual fitted IC/cells unverified','iset_resistors':[{'ref':n,'value_in_engineering':attrs[n]['value'],'nets':[p['net'] for p in refs[n]['pins']]} for n in ['R46','R47']],'iset_parallel_ohm_if_library_values_correct':4.1,'ideal_formula_setpoint_A_outside_valid_range':1218/4.1,'not_a_prediction_of_actual_output_current':True,'fb_top_kohm':26.1,'fb_bottom_kohm':10,'max_voltage_from_1_205V_reference':1.205*(1+26.1/10),'rc_timer_R35_in_engineering':attrs['R35']['value'],'rc_timer_vendor_recommended_ohm_range':[20000,1000000],'ldo_library_output_ma':250,'esp_vendor_single_supply_recommended_ma_min':500,'assessment':'confirm battery chemistry/cell count, real BOM values/units, charge-current and timer networks, rail current/thermal budget; no EDA edits or power tests performed'}
 put(R/'electrical-review-points.json',electrical)
 print(json.dumps({'archived_files':len(rows),'bsp_signal_checks':'pass','pcb_components':len(pin),'status':'draft_alignment_only'},ensure_ascii=False))
if __name__=='__main__':main()
