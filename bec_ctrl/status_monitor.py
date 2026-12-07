import time
import threading
import tkinter as tk
from tkinter import ttk, messagebox

class StatusMonitor:
    def __init__(self, gui_app):
        self.gui_app = gui_app
        self.status_data = {}  # {port: {equipment_type: data}}
        self.last_update_time = {}
        self.selected_equipment = set()
        
    def set_equipment_selection(self, equipment_list):
        """Set which equipment to monitor"""
        self.selected_equipment = set(equipment_list)
        
    def parse_equipment_status(self, decoded_data, message_type):
        """Parse received message data and extract equipment status information"""
        try:
            if not decoded_data:
                return None
                
            if message_type == 'Status':
                return self._parse_status_message(decoded_data)
            elif message_type == 'NodeStatus':
                return self._parse_node_status_message(decoded_data)
            elif message_type == 'PowerCircuitStatus':
                return self._parse_power_circuit_status(decoded_data)
            elif message_type in ['GNSSFix', 'GNSSFix2']:
                return self._parse_gnss_status(decoded_data, message_type)
            elif message_type == 'BatteryInfo':
                return self._parse_battery_info(decoded_data)
            elif message_type == 'DeviceTemperature':
                return self._parse_device_temperature(decoded_data)
            elif message_type == 'StaticTemperature':
                return self._parse_static_temperature(decoded_data)
            elif message_type == 'StaticPressure':
                return self._parse_static_pressure(decoded_data)
            elif message_type == 'RawAirData':
                return self._parse_raw_air_data(decoded_data)
            elif message_type == 'RawIMU':
                return self._parse_raw_imu(decoded_data)
            elif message_type == 'AHRS_Solution':
                return self._parse_ahrs_solution(decoded_data)
            elif message_type == 'ActuatorStatus':
                return self._parse_actuator_status(decoded_data)
            elif message_type == 'CameraGimbalStatus':
                return self._parse_camera_gimbal_status(decoded_data)
            elif message_type == 'Panic':
                return self._parse_panic_status(decoded_data)
                
            return None
        except Exception as e:
            self.gui_app.log_message(f"Error parsing {message_type}: {e}")
            return None

    def update_status(self, port, message_type, equipment_data):
        """Update status data for a port and equipment type"""
        if port not in self.status_data:
            self.status_data[port] = {}
            
        self.status_data[port][message_type] = equipment_data
        self.last_update_time[port] = time.time()

    def get_monitored_equipment(self, port):
        """Get status only for monitored equipment"""
        if port not in self.status_data:
            return {}
            
        if not self.selected_equipment:
            return self.status_data[port]
            
        return {eq: data for eq, data in self.status_data[port].items() 
                if eq in self.selected_equipment}

    def _parse_status_message(self, decoded_data):
        """Parse Status message for LoRa/GNSS information"""
        status_info = {
            'type': 'Status',
            'beacon_mode': decoded_data.get('Bmode', 'N/A'),
            'tx_link_info': decoded_data.get('TxLinkInfo', 'N/A'),
            'rx_link_info': decoded_data.get('RxLinkInfo', 'N/A')
        }
        
        # Local LoRa info
        local_lora = decoded_data.get('LocalLoraInfo', {})
        if local_lora:
            status_info.update({
                'local_lora_tx': local_lora.get('frames_tx', 0),
                'local_lora_rx': local_lora.get('frames_rx', 0),
                'local_lora_rssi': local_lora.get('RSSI', 0),
                'local_lora_snr': local_lora.get('SNR', 0)
            })
        
        # Remote LoRa info
        remote_lora = decoded_data.get('RemoteLoraInfo', {})
        if remote_lora:
            status_info.update({
                'remote_lora_tx': remote_lora.get('frames_tx', 0),
                'remote_lora_rx': remote_lora.get('frames_rx', 0),
                'remote_lora_rssi': remote_lora.get('RSSI', 0),
                'remote_lora_snr': remote_lora.get('SNR', 0)
            })
        
        # Local GNSS info
        local_gnss = decoded_data.get('LocalGnssInfo', {})
        if local_gnss:
            status_info.update({
                'local_gnss_lat': local_gnss.get('latitude_deg'),
                'local_gnss_lon': local_gnss.get('longitude_deg'),
                'local_gnss_sats': local_gnss.get('sats_used', 0),
                'local_gnss_status': local_gnss.get('GNSS_status', 'N/A')
            })
        
        # Remote GNSS info
        remote_gnss = decoded_data.get('RemoteGnssInfo', {})
        if remote_gnss:
            status_info.update({
                'remote_gnss_lat': remote_gnss.get('latitude_deg'),
                'remote_gnss_lon': remote_gnss.get('longitude_deg'),
                'remote_gnss_sats': remote_gnss.get('sats_used', 0),
                'remote_gnss_status': remote_gnss.get('GNSS_status', 'N/A')
            })
        
        return status_info

    def _parse_node_status_message(self, decoded_data):
        """Parse NodeStatus message"""
        return {
            'type': 'NodeStatus',
            'uptime_sec': decoded_data.get('uptime_sec', 0),
            'health': decoded_data.get('health', 3),
            'mode': decoded_data.get('mode', 7),
            'vendor_status': decoded_data.get('vendor_specific_status_code', 0)
        }

    def _parse_power_circuit_status(self, decoded_data):
        """Parse PowerCircuitStatus message"""
        circuit_id = decoded_data.get('circuit_id', 0)
        return {
            'type': 'PowerCircuitStatus',
            'circuit_id': circuit_id,
            'voltage': decoded_data.get('voltage', 0),
            'current': decoded_data.get('current', 0),
            'status': 'Active' if decoded_data.get('voltage', 0) > 0 else 'Inactive'
        }

    def _parse_gnss_status(self, decoded_data, message_type):
        """Parse GNSSFix/GNSSFix2 messages"""
        return {
            'type': message_type,
            'latitude': decoded_data.get('latitude_deg'),
            'longitude': decoded_data.get('longitude_deg'),
            'altitude': decoded_data.get('altitude_m'),
            'sats_used': decoded_data.get('sats_used', 0),
            'status': decoded_data.get('status', 0),
            'fix_ok': decoded_data.get('status', 0) == 2
        }

    def _parse_battery_info(self, decoded_data):
        """Parse BatteryInfo message"""
      
        return {
            'type': 'BatteryInfo',
            'voltage': decoded_data.get('voltage', 0),
            'current': decoded_data.get('current', 0),
            'temperature': decoded_data.get('temperature', 0),
            'state_of_charge': decoded_data.get('state_of_charge_pct', 0),
            'status_flags':  decoded_data.get('status_flags',0)
        }

    def _parse_device_temperature(self, decoded_data):
        """Parse DeviceTemperature message"""
        return {
            'type': 'DeviceTemperature',
            'device_id': decoded_data.get('device_id', 0),
            'temperature': decoded_data.get('temperature', 0),
            'error_flags': decoded_data.get('error_flags', 0)
        }

    def _parse_static_temperature(self, decoded_data):
        """Parse StaticTemperature message"""
        return {
            'type': 'StaticTemperature',
            'temperature': decoded_data.get('temperature', 0)
        }

    def _parse_static_pressure(self, decoded_data):
        """Parse StaticPressure message"""
        return {
            'type': 'StaticPressure',
            'static_pressure': decoded_data.get('static_pressure', 0),
            'pressure_variance': decoded_data.get('static_pressure_variance', 0)
        }

    def _parse_raw_air_data(self, decoded_data):
        """Parse RawAirData message"""
        return {
            'type': 'RawAirData',
            'static_pressure': decoded_data.get('static_pressure', 0),
            'diff_pressure': decoded_data.get('differential_pressure', 0),
            'static_temp': decoded_data.get('static_pressure_sensor_temperature', 0),
            'diff_temp': decoded_data.get('differential_pressure_sensor_temperature', 0),
            'air_temp': decoded_data.get('static_air_temperature', 0),
            'pitot_temp': decoded_data.get('pitot_temperature', 0)
        }

    def _parse_raw_imu(self, decoded_data):
        """Parse RawIMU message"""
        accel = decoded_data.get('accelerometer', [0, 0, 0])
        gyro = decoded_data.get('gyroscope', [0, 0, 0])
        
        return {
            'type': 'RawIMU',
            'accel_x': accel[0] if len(accel) > 0 else 0,
            'accel_y': accel[1] if len(accel) > 1 else 0,
            'accel_z': accel[2] if len(accel) > 2 else 0,
            'gyro_x': gyro[0] if len(gyro) > 0 else 0,
            'gyro_y': gyro[1] if len(gyro) > 1 else 0,
            'gyro_z': gyro[2] if len(gyro) > 2 else 0
        }

    def _parse_ahrs_solution(self, decoded_data):
        """Parse AHRS_Solution message"""
        orientation = decoded_data.get('orientation_xyzw', [0, 0, 0, 1])
        
        return {
            'type': 'AHRS_Solution',
            'quat_w': orientation[3] if len(orientation) > 3 else 1,
            'quat_x': orientation[0] if len(orientation) > 0 else 0,
            'quat_y': orientation[1] if len(orientation) > 1 else 0,
            'quat_z': orientation[2] if len(orientation) > 2 else 0
        }

    def _parse_actuator_status(self, decoded_data):
        """Parse ActuatorStatus message"""
        return {
            'type': 'ActuatorStatus',
            'actuator_id': decoded_data.get('actuator_id', 0),
            'position': decoded_data.get('position', 0),
            'force': decoded_data.get('force', 0),
            'speed': decoded_data.get('speed', 0)
        }

    def _parse_camera_gimbal_status(self, decoded_data):
        """Parse CameraGimbalStatus message"""
        return {
            'type': 'CameraGimbalStatus',
            'gimbal_id': decoded_data.get('gimbal_id', 0),
            'mode': decoded_data.get('mode', 0)
        }

    def _parse_panic_status(self, decoded_data):
        """Parse Panic message"""
        return {
            'type': 'Panic',
            'reason_text': decoded_data.get('reason_text', 'Unknown'),
            'min_messages': decoded_data.get('min_messages', 0),
            'max_interval': decoded_data.get('max_interval_ms', 0)
        }


class StatusMonitorGUI:
    def __init__(self, parent, status_monitor):
        self.parent = parent
        self.monitor = status_monitor
        self.equipment_vars = {}
        self.tabs = {}
        self.create_widgets()
        
    def create_widgets(self):
        """Create the status monitor GUI widgets"""
        # Create notebook for different equipment types
        self.notebook = ttk.Notebook(self.parent)
        self.notebook.pack(fill="both", expand=True)
        
        # Create tabs for each equipment type
        self.setup_equipment_tabs()
        
    def setup_equipment_tabs(self):
        """Setup all equipment status tabs"""
        # LoRa/GNSS Status Tab
        self.tabs['LoRa/GNSS Status'] = ttk.Frame(self.notebook)
        self.setup_lora_gnss_tab(self.tabs['LoRa/GNSS Status'])
        self.notebook.add(self.tabs['LoRa/GNSS Status'], text="LoRa/GNSS Status")
        
        # System Status Tab
        self.tabs['System Status'] = ttk.Frame(self.notebook)
        self.setup_system_tab(self.tabs['System Status'])
        self.notebook.add(self.tabs['System Status'], text="System Status")
        
        # Power Circuits Tab
        self.tabs['Power Circuits'] = ttk.Frame(self.notebook)
        self.setup_power_tab(self.tabs['Power Circuits'])
        self.notebook.add(self.tabs['Power Circuits'], text="Power Circuits")
        
        # GNSS Status Tab
        self.tabs['GNSS Status'] = ttk.Frame(self.notebook)
        self.setup_gnss_tab(self.tabs['GNSS Status'])
        self.notebook.add(self.tabs['GNSS Status'], text="GNSS Status")
        
        # Air Data Tab
        self.tabs['Air Data'] = ttk.Frame(self.notebook)
        self.setup_air_data_tab(self.tabs['Air Data'])
        self.notebook.add(self.tabs['Air Data'], text="Air Data")
        
        # IMU Data Tab
        self.tabs['IMU Data'] = ttk.Frame(self.notebook)
        self.setup_imu_tab(self.tabs['IMU Data'])
        self.notebook.add(self.tabs['IMU Data'], text="IMU Data")
        
        # AHRS Data Tab
        self.tabs['AHRS Data'] = ttk.Frame(self.notebook)
        self.setup_ahrs_tab(self.tabs['AHRS Data'])
        self.notebook.add(self.tabs['AHRS Data'], text="AHRS Data")
        
        # Actuators Tab
        self.tabs['Actuators'] = ttk.Frame(self.notebook)
        self.setup_actuators_tab(self.tabs['Actuators'])
        self.notebook.add(self.tabs['Actuators'], text="Actuators")
        
        # Gimbal Tab
        self.tabs['Gimbal'] = ttk.Frame(self.notebook)
        self.setup_gimbal_tab(self.tabs['Gimbal'])
        self.notebook.add(self.tabs['Gimbal'], text="Gimbal")
        
    def setup_lora_gnss_tab(self, parent):
        """Setup LoRa/GNSS status display"""
        # Local LoRa
        local_lora_frame = ttk.LabelFrame(parent, text="Local LoRa", padding="5")
        local_lora_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(local_lora_frame, text="TX Count:").grid(row=0, column=0, sticky="w")
        self.local_lora_tx = ttk.Label(local_lora_frame, text="0")
        self.local_lora_tx.grid(row=0, column=1, sticky="w")
        
        ttk.Label(local_lora_frame, text="RX Count:").grid(row=1, column=0, sticky="w")
        self.local_lora_rx = ttk.Label(local_lora_frame, text="0")
        self.local_lora_rx.grid(row=1, column=1, sticky="w")
        
        ttk.Label(local_lora_frame, text="RSSI:").grid(row=0, column=2, sticky="w", padx=(20,0))
        self.local_lora_rssi = ttk.Label(local_lora_frame, text="0 dBm")
        self.local_lora_rssi.grid(row=0, column=3, sticky="w")
        
        ttk.Label(local_lora_frame, text="SNR:").grid(row=1, column=2, sticky="w", padx=(20,0))
        self.local_lora_snr = ttk.Label(local_lora_frame, text="0 dB")
        self.local_lora_snr.grid(row=1, column=3, sticky="w")
        
        # Remote LoRa
        remote_lora_frame = ttk.LabelFrame(parent, text="Remote LoRa", padding="5")
        remote_lora_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(remote_lora_frame, text="TX Count:").grid(row=0, column=0, sticky="w")
        self.remote_lora_tx = ttk.Label(remote_lora_frame, text="0")
        self.remote_lora_tx.grid(row=0, column=1, sticky="w")
        
        ttk.Label(remote_lora_frame, text="RX Count:").grid(row=1, column=0, sticky="w")
        self.remote_lora_rx = ttk.Label(remote_lora_frame, text="0")
        self.remote_lora_rx.grid(row=1, column=1, sticky="w")
        
        ttk.Label(remote_lora_frame, text="RSSI:").grid(row=0, column=2, sticky="w", padx=(20,0))
        self.remote_lora_rssi = ttk.Label(remote_lora_frame, text="0 dBm")
        self.remote_lora_rssi.grid(row=0, column=3, sticky="w")
        
        ttk.Label(remote_lora_frame, text="SNR:").grid(row=1, column=2, sticky="w", padx=(20,0))
        self.remote_lora_snr = ttk.Label(remote_lora_frame, text="0 dB")
        self.remote_lora_snr.grid(row=1, column=3, sticky="w")
        
        # Mode information
        mode_frame = ttk.LabelFrame(parent, text="Beacon Mode", padding="5")
        mode_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(mode_frame, text="Current Mode:").grid(row=0, column=0, sticky="w")
        self.beacon_mode = ttk.Label(mode_frame, text="Unknown")
        self.beacon_mode.grid(row=0, column=1, sticky="w")
        
        ttk.Label(mode_frame, text="TX Link Info:").grid(row=1, column=0, sticky="w")
        self.tx_link_info = ttk.Label(mode_frame, text="Unknown")
        self.tx_link_info.grid(row=1, column=1, sticky="w")
        
        ttk.Label(mode_frame, text="RX Link Info:").grid(row=2, column=0, sticky="w")
        self.rx_link_info = ttk.Label(mode_frame, text="Unknown")
        self.rx_link_info.grid(row=2, column=1, sticky="w")
        
    def setup_system_tab(self, parent):
        """Setup system status display"""
        # Node Status
        node_frame = ttk.LabelFrame(parent, text="Node Status", padding="5")
        node_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(node_frame, text="Uptime:").grid(row=0, column=0, sticky="w")
        self.node_uptime = ttk.Label(node_frame, text="00:00:00")
        self.node_uptime.grid(row=0, column=1, sticky="w")
        
        ttk.Label(node_frame, text="Health:").grid(row=1, column=0, sticky="w")
        self.node_health = ttk.Label(node_frame, text="Unknown")
        self.node_health.grid(row=1, column=1, sticky="w")
        
        ttk.Label(node_frame, text="Mode:").grid(row=2, column=0, sticky="w")
        self.node_mode = ttk.Label(node_frame, text="Unknown")
        self.node_mode.grid(row=2, column=1, sticky="w")
        
        ttk.Label(node_frame, text="Vendor Status:").grid(row=3, column=0, sticky="w")
        self.node_vendor_status = ttk.Label(node_frame, text="0")
        self.node_vendor_status.grid(row=3, column=1, sticky="w")
        
        # Battery Info
        battery_frame = ttk.LabelFrame(parent, text="Battery", padding="5")
        battery_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(battery_frame, text="Voltage:").grid(row=0, column=0, sticky="w")
        self.battery_voltage = ttk.Label(battery_frame, text="0.0 V")
        self.battery_voltage.grid(row=0, column=1, sticky="w")
        
        ttk.Label(battery_frame, text="Current:").grid(row=1, column=0, sticky="w")
        self.battery_current = ttk.Label(battery_frame, text="0.0 A")
        self.battery_current.grid(row=1, column=1, sticky="w")
        
        ttk.Label(battery_frame, text="State of Charge:").grid(row=2, column=0, sticky="w")
        self.battery_soc = ttk.Label(battery_frame, text="0%")
        self.battery_soc.grid(row=2, column=1, sticky="w")
        
        ttk.Label(battery_frame, text="Temperature:").grid(row=3, column=0, sticky="w")
        self.battery_temp = ttk.Label(battery_frame, text="0.0 K")
        self.battery_temp.grid(row=3, column=1, sticky="w")
        
    def setup_power_tab(self, parent):
        """Setup power circuit status display"""
        # Circuit 7420
        circuit_7420_frame = ttk.LabelFrame(parent, text="Circuit 7420", padding="5")
        circuit_7420_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(circuit_7420_frame, text="Voltage:").grid(row=0, column=0, sticky="w")
        self.circuit_7420_voltage = ttk.Label(circuit_7420_frame, text="0.0 V")
        self.circuit_7420_voltage.grid(row=0, column=1, sticky="w")
        
        ttk.Label(circuit_7420_frame, text="Current:").grid(row=1, column=0, sticky="w")
        self.circuit_7420_current = ttk.Label(circuit_7420_frame, text="0.0 A")
        self.circuit_7420_current.grid(row=1, column=1, sticky="w")
        
        ttk.Label(circuit_7420_frame, text="Status:").grid(row=2, column=0, sticky="w")
        self.circuit_7420_status = ttk.Label(circuit_7420_frame, text="Unknown")
        self.circuit_7420_status.grid(row=2, column=1, sticky="w")
        
        # Circuit 3720
        circuit_3720_frame = ttk.LabelFrame(parent, text="Circuit 3720", padding="5")
        circuit_3720_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(circuit_3720_frame, text="Voltage:").grid(row=0, column=0, sticky="w")
        self.circuit_3720_voltage = ttk.Label(circuit_3720_frame, text="0.0 V")
        self.circuit_3720_voltage.grid(row=0, column=1, sticky="w")
        
        ttk.Label(circuit_3720_frame, text="Current:").grid(row=1, column=0, sticky="w")
        self.circuit_3720_current = ttk.Label(circuit_3720_frame, text="0.0 A")
        self.circuit_3720_current.grid(row=1, column=1, sticky="w")
        
        ttk.Label(circuit_3720_frame, text="Status:").grid(row=2, column=0, sticky="w")
        self.circuit_3720_status = ttk.Label(circuit_3720_frame, text="Unknown")
        self.circuit_3720_status.grid(row=2, column=1, sticky="w")
        
        # Circuit 3320
        circuit_3320_frame = ttk.LabelFrame(parent, text="Circuit 3320", padding="5")
        circuit_3320_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(circuit_3320_frame, text="Voltage:").grid(row=0, column=0, sticky="w")
        self.circuit_3320_voltage = ttk.Label(circuit_3320_frame, text="0.0 V")
        self.circuit_3320_voltage.grid(row=0, column=1, sticky="w")
        
        ttk.Label(circuit_3320_frame, text="Status:").grid(row=1, column=0, sticky="w")
        self.circuit_3320_status = ttk.Label(circuit_3320_frame, text="Unknown")
        self.circuit_3320_status.grid(row=1, column=1, sticky="w")
        
    def setup_gnss_tab(self, parent):
        """Setup GNSS status display"""
        # Local GNSS
        local_frame = ttk.LabelFrame(parent, text="Local GNSS", padding="5")
        local_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(local_frame, text="Fix:").grid(row=0, column=0, sticky="w")
        self.local_gnss_fix = ttk.Label(local_frame, text="No Fix")
        self.local_gnss_fix.grid(row=0, column=1, sticky="w")
        
        ttk.Label(local_frame, text="Satellites:").grid(row=1, column=0, sticky="w")
        self.local_gnss_sats = ttk.Label(local_frame, text="0")
        self.local_gnss_sats.grid(row=1, column=1, sticky="w")
        
        ttk.Label(local_frame, text="Latitude:").grid(row=2, column=0, sticky="w")
        self.local_gnss_lat = ttk.Label(local_frame, text="0.0")
        self.local_gnss_lat.grid(row=2, column=1, sticky="w")
        
        ttk.Label(local_frame, text="Longitude:").grid(row=3, column=0, sticky="w")
        self.local_gnss_lon = ttk.Label(local_frame, text="0.0")
        self.local_gnss_lon.grid(row=3, column=1, sticky="w")
        
    def setup_air_data_tab(self, parent):
        """Setup air data status display"""
        # Static Temperature
        temp_frame = ttk.LabelFrame(parent, text="Static Temperature", padding="5")
        temp_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(temp_frame, text="Temperature:").grid(row=0, column=0, sticky="w")
        self.static_temp = ttk.Label(temp_frame, text="0.0 K")
        self.static_temp.grid(row=0, column=1, sticky="w")
        
        # Static Pressure
        pressure_frame = ttk.LabelFrame(parent, text="Static Pressure", padding="5")
        pressure_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(pressure_frame, text="Pressure:").grid(row=0, column=0, sticky="w")
        self.static_pressure = ttk.Label(pressure_frame, text="0.0 Pa")
        self.static_pressure.grid(row=0, column=1, sticky="w")
        
        # Raw Air Data
        raw_air_frame = ttk.LabelFrame(parent, text="Raw Air Data", padding="5")
        raw_air_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(raw_air_frame, text="Static Pressure:").grid(row=0, column=0, sticky="w")
        self.raw_static_pressure = ttk.Label(raw_air_frame, text="0.0 Pa")
        self.raw_static_pressure.grid(row=0, column=1, sticky="w")
        
        ttk.Label(raw_air_frame, text="Diff Pressure:").grid(row=1, column=0, sticky="w")
        self.raw_diff_pressure = ttk.Label(raw_air_frame, text="0.0 Pa")
        self.raw_diff_pressure.grid(row=1, column=1, sticky="w")
        
        ttk.Label(raw_air_frame, text="Static Temp:").grid(row=2, column=0, sticky="w")
        self.raw_static_temp = ttk.Label(raw_air_frame, text="0.0 K")
        self.raw_static_temp.grid(row=2, column=1, sticky="w")
        
    def setup_imu_tab(self, parent):
        """Setup IMU data display"""
        # Accelerometer
        accel_frame = ttk.LabelFrame(parent, text="Accelerometer", padding="5")
        accel_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(accel_frame, text="X:").grid(row=0, column=0, sticky="w")
        self.accel_x = ttk.Label(accel_frame, text="0.0 m/s²")
        self.accel_x.grid(row=0, column=1, sticky="w")
        
        ttk.Label(accel_frame, text="Y:").grid(row=1, column=0, sticky="w")
        self.accel_y = ttk.Label(accel_frame, text="0.0 m/s²")
        self.accel_y.grid(row=1, column=1, sticky="w")
        
        ttk.Label(accel_frame, text="Z:").grid(row=2, column=0, sticky="w")
        self.accel_z = ttk.Label(accel_frame, text="0.0 m/s²")
        self.accel_z.grid(row=2, column=1, sticky="w")
        
        # Gyroscope
        gyro_frame = ttk.LabelFrame(parent, text="Gyroscope", padding="5")
        gyro_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(gyro_frame, text="X:").grid(row=0, column=0, sticky="w")
        self.gyro_x = ttk.Label(gyro_frame, text="0.0 rad/s")
        self.gyro_x.grid(row=0, column=1, sticky="w")
        
        ttk.Label(gyro_frame, text="Y:").grid(row=1, column=0, sticky="w")
        self.gyro_y = ttk.Label(gyro_frame, text="0.0 rad/s")
        self.gyro_y.grid(row=1, column=1, sticky="w")
        
        ttk.Label(gyro_frame, text="Z:").grid(row=2, column=0, sticky="w")
        self.gyro_z = ttk.Label(gyro_frame, text="0.0 rad/s")
        self.gyro_z.grid(row=2, column=1, sticky="w")
        
    def setup_ahrs_tab(self, parent):
        """Setup AHRS data display"""
        # Orientation
        orient_frame = ttk.LabelFrame(parent, text="Orientation (Quaternion)", padding="5")
        orient_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(orient_frame, text="W:").grid(row=0, column=0, sticky="w")
        self.quat_w = ttk.Label(orient_frame, text="0.0")
        self.quat_w.grid(row=0, column=1, sticky="w")
        
        ttk.Label(orient_frame, text="X:").grid(row=1, column=0, sticky="w")
        self.quat_x = ttk.Label(orient_frame, text="0.0")
        self.quat_x.grid(row=1, column=1, sticky="w")
        
        ttk.Label(orient_frame, text="Y:").grid(row=2, column=0, sticky="w")
        self.quat_y = ttk.Label(orient_frame, text="0.0")
        self.quat_y.grid(row=2, column=1, sticky="w")
        
        ttk.Label(orient_frame, text="Z:").grid(row=3, column=0, sticky="w")
        self.quat_z = ttk.Label(orient_frame, text="0.0")
        self.quat_z.grid(row=3, column=1, sticky="w")
        
    def setup_actuators_tab(self, parent):
        """Setup actuators status display"""
        # Actuator 1
        act1_frame = ttk.LabelFrame(parent, text="Actuator 1", padding="5")
        act1_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(act1_frame, text="Position:").grid(row=0, column=0, sticky="w")
        self.act1_pos = ttk.Label(act1_frame, text="0.0")
        self.act1_pos.grid(row=0, column=1, sticky="w")
        
        ttk.Label(act1_frame, text="Force:").grid(row=1, column=0, sticky="w")
        self.act1_force = ttk.Label(act1_frame, text="0.0")
        self.act1_force.grid(row=1, column=1, sticky="w")
        
        ttk.Label(act1_frame, text="Speed:").grid(row=2, column=0, sticky="w")
        self.act1_speed = ttk.Label(act1_frame, text="0.0")
        self.act1_speed.grid(row=2, column=1, sticky="w")
        
    def setup_gimbal_tab(self, parent):
        """Setup gimbal status display"""
        # Gimbal Status
        gimbal_frame = ttk.LabelFrame(parent, text="Camera Gimbal", padding="5")
        gimbal_frame.pack(fill="x", pady=2, padx=5)
        
        ttk.Label(gimbal_frame, text="Gimbal ID:").grid(row=0, column=0, sticky="w")
        self.gimbal_id = ttk.Label(gimbal_frame, text="0")
        self.gimbal_id.grid(row=0, column=1, sticky="w")
        
        ttk.Label(gimbal_frame, text="Mode:").grid(row=1, column=0, sticky="w")
        self.gimbal_mode = ttk.Label(gimbal_frame, text="Unknown")
        self.gimbal_mode.grid(row=1, column=1, sticky="w")
        
    def update_status_display(self, port, status_data):
        """Update the status display with new data"""
        try:
            # Update each equipment type
            for equipment_type, data in status_data.items():
                if equipment_type == 'Status':
                    self.update_lora_gnss_display(data)
                elif equipment_type == 'NodeStatus':
                    self.update_system_display(data)
                elif equipment_type == 'PowerCircuitStatus':
                    self.update_power_display(data)
                elif equipment_type in ['GNSSFix', 'GNSSFix2']:
                    self.update_gnss_display(data, equipment_type)
                elif equipment_type == 'BatteryInfo':
                    self.update_battery_display(data)
                elif equipment_type == 'DeviceTemperature':
                    self.update_temperature_display(data)
                elif equipment_type == 'StaticTemperature':
                    self.update_air_data_display(data)
                elif equipment_type == 'StaticPressure':
                    self.update_air_data_display(data)
                elif equipment_type == 'RawAirData':
                    self.update_air_data_display(data)
                elif equipment_type == 'RawIMU':
                    self.update_imu_display(data)
                elif equipment_type == 'AHRS_Solution':
                    self.update_ahrs_display(data)
                elif equipment_type == 'ActuatorStatus':
                    self.update_actuators_display(data)
                elif equipment_type == 'CameraGimbalStatus':
                    self.update_gimbal_display(data)
                elif equipment_type == 'Panic':
                    self.update_panic_display(data)
                    
        except Exception as e:
            print(f"Error updating status display: {e}")

    def update_lora_gnss_display(self, data):
        """Update LoRa/GNSS status display"""
        # Local LoRa
        if 'local_lora_tx' in data:
            self.local_lora_tx.config(text=str(data['local_lora_tx']))
            self.local_lora_rx.config(text=str(data['local_lora_rx']))
            self.local_lora_rssi.config(text=f"{data['local_lora_rssi']} dBm")
            self.local_lora_snr.config(text=f"{data['local_lora_snr']} dB")
        
        # Remote LoRa
        if 'remote_lora_tx' in data:
            self.remote_lora_tx.config(text=str(data['remote_lora_tx']))
            self.remote_lora_rx.config(text=str(data['remote_lora_rx']))
            self.remote_lora_rssi.config(text=f"{data['remote_lora_rssi']} dBm")
            self.remote_lora_snr.config(text=f"{data['remote_lora_snr']} dB")
        
        # Mode info
        if 'beacon_mode' in data:
            self.beacon_mode.config(text=str(data['beacon_mode']))
            self.tx_link_info.config(text=str(data['tx_link_info']))
            self.rx_link_info.config(text=str(data['rx_link_info']))

    def update_system_display(self, data):
        """Update system status display"""
        # Node status
        if 'uptime_sec' in data:
            hours = data['uptime_sec'] // 3600
            minutes = (data['uptime_sec'] % 3600) // 60
            seconds = data['uptime_sec'] % 60
            self.node_uptime.config(text=f"{hours:02d}:{minutes:02d}:{seconds:02d}")
            
            health_map = {0: "OK", 1: "WARNING", 2: "ERROR", 3: "CRITICAL"}
            mode_map = {0: "OPERATIONAL", 1: "INITIALIZATION", 2: "MAINTENANCE", 
                    3: "SOFTWARE_UPDATE", 7: "OFFLINE"}
            
            self.node_health.config(text=health_map.get(data['health'], "UNKNOWN"))
            self.node_mode.config(text=mode_map.get(data['mode'], "UNKNOWN"))
            self.node_vendor_status.config(text=str(data.get('vendor_status', 0)))

    def update_power_display(self, data):
        """Update power circuit display"""
        circuit_id = data.get('circuit_id', 0)
        voltage = data.get('voltage', 0)
        current = data.get('current', 0)
        status = data.get('status', 'Unknown')
        
        if circuit_id == 7420:
            self.circuit_7420_voltage.config(text=f"{voltage:.1f} V")
            self.circuit_7420_current.config(text=f"{current:.1f} A")
            self.circuit_7420_status.config(text=status)
        elif circuit_id == 3720:
            self.circuit_3720_voltage.config(text=f"{voltage:.1f} V")
            self.circuit_3720_current.config(text=f"{current:.1f} A")
            self.circuit_3720_status.config(text=status)
        elif circuit_id == 3320:
            self.circuit_3320_voltage.config(text=f"{voltage:.1f} V")
            self.circuit_3320_status.config(text=status)

    def update_gnss_display(self, data, message_type):
        """Update GNSS display"""
        if 'latitude' in data and data['latitude'] is not None:
            self.local_gnss_lat.config(text=f"{data['latitude']:.6f}")
            self.local_gnss_lon.config(text=f"{data['longitude']:.6f}")
            self.local_gnss_sats.config(text=str(data['sats_used']))
            self.local_gnss_fix.config(text="Fix OK" if data.get('fix_ok', False) else "No Fix")

    def update_battery_display(self, data):
        """Update battery display"""
        if 'voltage' in data:
            self.battery_voltage.config(text=f"{data['voltage']:.1f} V")
            self.battery_current.config(text=f"{data['current']:.1f} A")
            self.battery_soc.config(text=f"{data['state_of_charge']:.0f}%")
            self.battery_temp.config(text=f"{data['temperature']:.1f} K")

    def update_temperature_display(self, data):
        """Update temperature display"""
        if 'temperature' in data:
            self.static_temp.config(text=f"{data['temperature']:.1f} K")

    def update_air_data_display(self, data):
        """Update air data display"""
        if 'static_pressure' in data:
            self.static_pressure.config(text=f"{data['static_pressure']:.1f} Pa")
        if 'static_temp' in data:
            self.raw_static_temp.config(text=f"{data['static_temp']:.1f} K")
        if 'diff_pressure' in data:
            self.raw_diff_pressure.config(text=f"{data['diff_pressure']:.1f} Pa")

    def update_imu_display(self, data):
        """Update IMU display"""
        if 'accel_x' in data:
            self.accel_x.config(text=f"{data['accel_x']:.2f} m/s²")
            self.accel_y.config(text=f"{data['accel_y']:.2f} m/s²")
            self.accel_z.config(text=f"{data['accel_z']:.2f} m/s²")
        if 'gyro_x' in data:
            self.gyro_x.config(text=f"{data['gyro_x']:.2f} rad/s")
            self.gyro_y.config(text=f"{data['gyro_y']:.2f} rad/s")
            self.gyro_z.config(text=f"{data['gyro_z']:.2f} rad/s")

    def update_ahrs_display(self, data):
        """Update AHRS display"""
        if 'quat_w' in data:
            self.quat_w.config(text=f"{data['quat_w']:.3f}")
            self.quat_x.config(text=f"{data['quat_x']:.3f}")
            self.quat_y.config(text=f"{data['quat_y']:.3f}")
            self.quat_z.config(text=f"{data['quat_z']:.3f}")

    def update_actuators_display(self, data):
        """Update actuators display"""
        if 'position' in data:
            self.act1_pos.config(text=f"{data['position']:.2f}")
            self.act1_force.config(text=f"{data['force']:.2f}")
            self.act1_speed.config(text=f"{data['speed']:.2f}")

    def update_gimbal_display(self, data):
        """Update gimbal display"""
        if 'gimbal_id' in data:
            self.gimbal_id.config(text=str(data['gimbal_id']))
            self.gimbal_mode.config(text=str(data['mode']))

    def update_panic_display(self, data):
        """Update panic display"""
        if 'reason_text' in data:
            # You can add a panic display label if needed
            pass