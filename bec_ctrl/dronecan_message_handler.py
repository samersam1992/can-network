import sys
import os
import dronecan
import struct
import time
from datetime import datetime
import json
from dronecan_logger import DroneCANLogger
# from pyuavcan.transport import Transfer
class DroneCANMessageHandler:
    """
    Handles encoding, decoding, and processing of DroneCAN messages
    Based on the message types found in the beacon_canard.cpp analysis
    """
    
    def __init__(self, logger=None):
        self.logger = logger or DroneCANLogger()
        # Load custom DSDL (critical for beacon types)
        try:
            import sys, os
            # Determine the DSDL base once; prefer the packaged path in frozen builds
            if getattr(sys, 'frozen', False):
                dsdl_base = os.path.join(sys._MEIPASS, 'dronecan', 'dsdl_specs')
            else:
                # Use the installed package's dsdl_specs directory
                import dronecan
                dsdl_base = os.path.join(os.path.dirname(dronecan.__file__), 'dsdl_specs')
            
            # Build a list of vendor namespace roots to avoid nested directory errors
            vendor_dirs = []
            for vendor in ('uavcan', 'ardupilot', 'cuav'):
                vp = os.path.join(dsdl_base, vendor)
                if os.path.isdir(vp):
                    vendor_dirs.append(vp)
            
            if not vendor_dirs:
                # Fallback to defaults if we couldn’t discover vendor directories
                dronecan.load_dsdl()
                self.logger.log_warning("No explicit DSDL namespaces found; loaded defaults.")
            elif len(vendor_dirs) == 1:
                dronecan.load_dsdl(vendor_dirs[0])
                self.logger.log_info(f"Loaded DSDL namespace: {os.path.basename(vendor_dirs[0])}")
            else:
                dronecan.load_dsdl(vendor_dirs)
                self.logger.log_info(
                    "Loaded DSDL namespaces: " + ", ".join(os.path.basename(v) for v in vendor_dirs)
                )
        except Exception as e:
            self.logger.log_error(f"Failed to load custom DSDL: {e}")
        
        # Message type mappings based on the analyzed firmware
        self.supported_messages = {
            # Service requests
            'GetNodeInfo': {
                'id': 1,  # UAVCAN_PROTOCOL_GETNODEINFO_ID
                'type': 'request',
                'description': 'Get node information'
            },
            'GetTransportStats': {
                'id': 2,  # UAVCAN_PROTOCOL_GETTRANSPORTSTATS_ID
                'type': 'request',
                'description': 'Get transport statistics'
            },
            # 'RestartNode': {
            #     'id': 5,  # UAVCAN_PROTOCOL_RESTARTNODE_ID
            #     'type': 'request',
            #     'description': 'Restart node'
            # },
            'GetSetParameter': {
                'id': 11,  # UAVCAN_PROTOCOL_PARAM_GETSET_ID
                'type': 'request',
                'description': 'Get or set parameter'
            },
            'ExecuteParameterOpcode': {
                'id': 12,  # UAVCAN_PROTOCOL_PARAM_EXECUTEOPCODE_ID
                'type': 'request',
                'description': 'Execute parameter opcode (save/erase)'
            },
            'BeginFirmwareUpdate': {
                'id': 40,  # UAVCAN_PROTOCOL_FILE_BEGINFIRMWAREUPDATE_ID
                'type': 'request',
                'description': 'Begin firmware update'
            },
            
            # Broadcast messages
            'NodeStatus': {
                'id': 341,  # UAVCAN_PROTOCOL_NODESTATUS_ID
                'type': 'broadcast',
                'description': 'Node status broadcast'
            },
            'PowerCircuitStatus': {
                'id': 1091,  # UAVCAN_EQUIPMENT_POWER_CIRCUITSTATUS_ID
                'type': 'broadcast',
                'description': 'Power circuit status'
            },
            'GNSSFix': {
                'id': 1060,  # UAVCAN_EQUIPMENT_GNSS_FIX_ID
                'type': 'broadcast',
                'description': 'GNSS fix information'
            },
            'GNSSFix2': {
                'id': 1061,  # UAVCAN_EQUIPMENT_GNSS_FIX2_ID
                'type': 'broadcast',
                'description': 'GNSS fix information (v2)'
            },
            'BatteryInfo': {
                'id': 1092,  # UAVCAN_EQUIPMENT_POWER_BATTERYINFO_ID
                'type': 'broadcast',
                'description': 'Battery information'
            } , 
            'DeviceTemperature': {
                'id': 1110,
                'type': 'broadcast', 
                'description': 'Device temperature'
            },
            'CameraGimbalStatus': {
                'id': 1044, 
                'type': 'broadcast', 
                'description': 'Camera gimbal status'
            },
            'CameraGimbalGEOPOICommand': {
                'id': 1041, 
                'type': 'broadcast', 
                'description': 'Camera gimbal GEO POI command'
            },
            'StaticTemperature': {
                'id': 1029, 
                'type': 'broadcast', 
                'description': 'Static temperature'
            },
            'StaticPressure': {
                'id': 1028, 
                'type': 'broadcast', 
                'description': 'Static air pressure'
            },
            'RawAirData': {
                'id': 1027,
                'type': 'broadcast', 
                'description': 'Raw air data'
            },
            'Sideslip': {
                'id': 1026, 
                'type': 'broadcast', 
                'description': 'Sideslip angle'
            },
            'AngleOfAttack': {
                'id': 1025, 
                'type': 'broadcast', 
                'description': 'Angle of attack'
            },
            'IndicatedAirspeed': {
                'id': 1021, 
                'type': 'broadcast', 
                'description': 'Indicated airspeed'
            },
            'TrueAirspeed': {
                'id': 1020, 
                'type': 'broadcast', 
                'description': 'True airspeed'
            },
            'RawIMU': {
                'id': 1003, 
                'type': 'broadcast', 
                'description': 'Raw IMU data'
            },
            'MagneticFieldStrength2': {
                'id': 1002, 
                'type': 'broadcast', 
                'description': 'Magnetic field strength (v2)'
            },
            'MagneticFieldStrength': {
                'id': 1001, 
                'type': 'broadcast', 
                'description': 'Magnetic field strength'
            },
            'AHRS_Solution': {
                'id': 1000, 
                'type': 'broadcast', 
                'description': 'AHRS solution'
            },
            'ActuatorStatus': {
                'id': 1011, 
                'type': 'broadcast', 
                'description': 'Actuator status'
            },
            'SetMode': {  # Fixed typo from 'MoseSet'
                'id': 1660,
                'type': 'broadcast',
                'description': 'SetMode beacon Info'
             },
            'Status': {
                'id': 1663,
                'type': 'broadcast',
                'description': 'Status beacon Info'
            },
            'Panic': {
                'id': 5,
                'type': 'broadcast',
                'description': 'Panic'
            }

        }
    
        
    def create_get_node_info_request(self, target_node_id):
        """Create a GetNodeInfo request"""
        try:
            request = dronecan.uavcan.protocol.GetNodeInfo()
            self.logger.log_sent_message(
                'GetNodeInfo', 
                node_id=target_node_id,
                data={'type': 'request'}
            )
            return request
            
        except ImportError as e:
            self.logger.log_error(f"Failed to import GetNodeInfoRequest: {e}")
            return None, None
        except Exception as e:
            self.logger.log_error(f"Error creating GetNodeInfo request: {e}")
            return None, None
    
    def create_restart_node_request(self, target_node_id, magic_number=0xACCE551B1E):
         try:
            # Correct way to create a service request
            request = dronecan.uavcan.protocol.RestartNode.Request()
            request.magic_number = magic_number
            self.logger.log_sent_message(
                'RestartNode',
                node_id=target_node_id,
                data={'magic_number': hex(magic_number)}
            )
            return request, target_node_id
         except Exception as e:
            self.logger.log_error(f"Error creating RestartNode request: {e}")
            return None, None
        
    def create_parameter_request(self, target_node_id, param_name=None, param_value=None, param_index=None):
        """Create a parameter get/set request"""
        try:
            from dronecan.dsdl.uavcan.protocol.param import GetSetRequest
            
            request = GetSetRequest()
            
            if param_name:
                request.name = param_name
            elif param_index is not None:
                request.index = param_index
                
            if param_value is not None:
                # Set the parameter value (assuming integer for now)
                request.value.integer_value = int(param_value)
                request.value.union_tag = 1  # INTEGER_VALUE tag
            
            self.logger.log_sent_message(
                'GetSetParameter',
                node_id=target_node_id,
                data={
                    'name': param_name,
                    'value': param_value,
                    'index': param_index
                }
            )
            
            return request, target_node_id
            
        except ImportError as e:
            self.logger.log_error(f"Failed to import GetSetRequest: {e}")
            return None, None
        except Exception as e:
            self.logger.log_error(f"Error creating parameter request: {e}")
            return None, None
    
    def create_node_status_broadcast(self, uptime_sec, health=0, mode=3, vendor_status=0):
        """Create a NodeStatus broadcast message"""
        try:
            status = dronecan.uavcan.protocol.NodeStatus()
            status.uptime_sec  = uptime_sec
            status.health = health  # 0=OK, 1=WARNING, 2=ERROR, 3=CRITICAL
            status.mode = mode      # 0=OPERATIONAL, 1=INITIALIZATION, 2=MAINTENANCE, 3=SOFTWARE_UPDATE, 7=OFFLINE
            status.vendor_specific_status_code = vendor_status                      
            self.logger.log_sent_message(
                'NodeStatus',
                data={
                    'uptime': uptime_sec,
                    'health': health,
                    'mode': mode,
                    'vendor_status': vendor_status
                }
            )
            
            return status
            
        except ImportError as e:
            self.logger.log_error(f"Failed to import NodeStatus: {e}")
            return None
        except Exception as e:
            self.logger.log_error(f"Error creating NodeStatus: {e}")
            return None
    
    # In your MessageHandler class...
    def create_circuit_status(self, circuit_id, voltage, current, error_flags=0):
        """
        Creates a uavcan.protocol.CircuitStatus message.
        Returns the message object or None on error.
        """
        try:
            # Use the correct, consistent message name
            status_msg = dronecan.uavcan.equipment.power.CircuitStatus()
            status_msg.circuit_id = circuit_id
            status_msg.voltage = voltage
            status_msg.current = current
            status_msg.error_flags = error_flags

            self.logger.log_sent_message(
                'CircuitStatus',  # Consistent naming
                data={
                    'circuit_id': circuit_id,
                    'voltage': voltage,
                    'current': current,
                    'error_flags': error_flags
                }
            )
            return status_msg

        except Exception as e:
            # A general exception handler is sufficient here.
            self.logger.log_error(f"Error creating CircuitStatus message: {e}")
            return None
    
    def create_gnss_fix(self, latitude_deg, longitude_deg, altitude_m=0, sats_used=0, status=0):
        """Create a GNSS Fix v1 broadcast message"""
        try:
            fix_msg = dronecan.uavcan.equipment.gnss.Fix()
            fix_msg.latitude_deg_1e8 = int(latitude_deg * 1e8)
            fix_msg.longitude_deg_1e8 = int(longitude_deg * 1e8)
            fix_msg.height_ellipsoid_mm = int(altitude_m)
            fix_msg.height_mse = int(altitude_m)
            fix_msg.status = status  # 0=NO_FIX, 1=TIME_ONLY, 2=2D_FIX, 3=3D_FIX
            fix_msg.ned_velocity = [0.0, 0.0, 0.0]  # Default zero velocity
            fix_msg.sats_used = sats_used
            self.logger.log_sent_message(
                'GNSSFix',
                data={
                    'latitude': latitude_deg,
                    'longitude': longitude_deg,
                    'altitude': altitude_m,
                    'sats_used': sats_used,
                    'status': status
                }
            )        
            return fix_msg
            
        except ImportError as e:
            self.logger.log_error(f"Failed to import GNSS Fix: {e}")
            return None
        except Exception as e:
            self.logger.log_error(f"Error creating GNSS Fix: {e}")
            return None
    def create_gnss_fix2(self, latitude_deg, longitude_deg, altitude_m=0, sats_used=0, status=0):
        """Create a GNSS Fix v1 broadcast message"""
        try:
            fix_msg = dronecan.uavcan.equipment.gnss.Fix2()
            fix_msg.latitude_deg_1e8 = int(latitude_deg * 1e8)
            fix_msg.longitude_deg_1e8 = int(longitude_deg * 1e8)
            fix_msg.height_ellipsoid_mm = int(altitude_m)
            fix_msg.height_mse = int(altitude_m)
            fix_msg.status = status  # 0=NO_FIX, 1=TIME_ONLY, 2=2D_FIX, 3=3D_FIX
            fix_msg.ned_velocity = [0.0, 0.0, 0.0]  # Default zero velocity
            fix_msg.sats_used = sats_used
            self.logger.log_sent_message(
                'GNSSFix',
                data={
                    'latitude': latitude_deg,
                    'longitude': longitude_deg,
                    'altitude': altitude_m,
                    'sats_used': sats_used,
                    'status': status
                }
            )        
            return fix_msg
            
        except ImportError as e:
            self.logger.log_error(f"Failed to import GNSS Fix2: {e}")
            return None
        except Exception as e:
            self.logger.log_error(f"Error creating GNSS Fix2: {e}")
            return None

    def decode_gnss_fix_v1(self, message_obj):
        """Decode GNSS Fix2 message"""
        try:
            return {
                'latitude_deg': getattr(message_obj, 'latitude_deg_1e8', None) / 1e8 if hasattr(message_obj, 'latitude_deg_1e8') else None,
                'longitude_deg': getattr(message_obj, 'longitude_deg_1e8', None) / 1e8 if hasattr(message_obj, 'longitude_deg_1e8') else None,
                'altitude_m': getattr(message_obj, 'height_ellipsoid_mm', None),
                'sats_used': getattr(message_obj, 'sats_used', None),
                'status': getattr(message_obj, 'status', None),
                'velocity_ned': getattr(message_obj, 'ned_velocity', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding GNSS Fix v1: {e}")
            return None

    def decode_gnss_fix_v2(self, message_obj):
        """Decode GNSS Fix v2 message"""
        try:
            return {
                'latitude_deg': getattr(message_obj, 'latitude_deg_1e8', None) / 1e8 if hasattr(message_obj, 'latitude_deg_1e8') else None,
                'longitude_deg': getattr(message_obj, 'longitude_deg_1e8', None) / 1e8 if hasattr(message_obj, 'longitude_deg_1e8') else None,
                'altitude_m': getattr(message_obj, 'height_ellipsoid_mm', None) / 1000.0 if hasattr(message_obj, 'height_ellipsoid_mm') else None,
                'sats_used': getattr(message_obj, 'sats_used', None),
                'status': getattr(message_obj, 'status', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding GNSS Fix v2: {e}")
            return None

    def handle_received_message(self, transfer, message_obj=None):
        """
        Handle a received DroneCAN message and return decoded data.
        Returns: decoded data dictionary or None
        """     
        try:
            source_node_id = transfer.source_node_id
            data_type_id = transfer.data_type_id
            
            # Try to get the decoded message object
            if message_obj is None and hasattr(transfer, 'message'):
                try:
                    message_obj = transfer.message
                except Exception as e:
                    self.logger.log_warning(f"Failed to access transfer.message: {e}")
                    return None
            
            # Find message type name
            message_type = self.get_message_type_by_id(data_type_id)
            
            if message_type:
                # Decode the specific message type
                decoded_data = None
                try:
                    if message_type == 'NodeStatus':
                        decoded_data = self.decode_node_status(message_obj)
                    elif message_type == 'request':
                        # Already handled in request callback; skip global decode
                        return None
                    elif message_type == 'PowerCircuitStatus':
                        decoded_data = self.decode_power_circuit_status(message_obj)
                    elif message_type == 'GNSSFix':
                        decoded_data = self.decode_gnss_fix_v1(message_obj)
                    elif message_type == 'GNSSFix2':
                        decoded_data = self.decode_gnss_fix_v2(message_obj)
                    elif message_type == 'BatteryInfo':
                        decoded_data = self.decode_battery_info(message_obj)
                    elif message_type == 'Status':
                        decoded_data = self.decode_beacon_status(transfer, message_obj)
                    elif message_type == 'DeviceTemperature':
                         decoded_data = self.decode_device_temperature(message_obj)
                    elif message_type == 'StaticTemperature':
                         decoded_data = self.decode_static_temperature(message_obj)
                    elif message_type =='CameraGimbalStatus':
                         decoded_data = self.decode_camera_gimbal_status(message_obj)
                    elif message_type =='StaticPressure':
                         decoded_data = self.decode_static_pressure(message_obj)
                    elif message_type =='RawAirData':
                        decoded_data = self.decode_raw_air_data(message_obj)
                    elif message_type =='Sideslip':
                        decoded_data = self.decode_sideslip(message_obj)
                    elif message_type =='AngleOfAttack':
                        decoded_data = self.decode_angle_of_attack(message_obj)
                    elif message_type =='IndicatedAirspeed':
                         decoded_data = self.decode_indicated_airspeed(message_obj)
                    elif message_type =='TrueAirspeed':
                         decoded_data = self.decode_true_airspeed(message_obj)
                    elif message_type =='RawIMU':
                         decoded_data = self.decode_raw_imu(message_obj)
                    elif message_type =='MagneticFieldStrength':
                         decoded_data = self.decode_magnetic_field_strength(message_obj)
                    elif message_type =='MagneticFieldStrength2':
                         decoded_data = self.decode_magnetic_field_strength2(message_obj)
                    elif message_type =='AHRS_Solution':
                         decoded_data = self.decode_ahrs_solution(message_obj)
                    elif message_type =='ActuatorStatus':
                         decoded_data = self.decode_actuator_status(message_obj)
                    elif message_type =='Panic':
                         decoded_data = self.decode_panic(message_obj)
                        
                        

                         
                    
                        
                except Exception as e:
                    self.logger.log_error(f"Error decoding {message_type}: {e}")
                    return None
                
                # Log the received message
                if decoded_data:
                    self.logger.log_received_message(
                        message_type,
                        source_node_id,
                        data=decoded_data,
                        raw_data=None
                    )
                    return decoded_data
                else:
                    self.logger.log_warning(
                        f"Failed to decode {message_type} message from node {source_node_id}"
                    )
                    return None
            else:
                # Log unknown message type
                self.logger.log_warning(
                    f"Unknown message type ID: {data_type_id} from node {source_node_id}"
                )
                return None
                
        except Exception as e:
            self.logger.log_error(f"Error handling received message: {e}")
            return None
        

    def create_battery_info(self, voltage, current, temperature, state_of_charge):
        """Create a BatteryInfo broadcast message"""
        try:
            # Use the correct message type
            battery_info = dronecan.uavcan.equipment.power.BatteryInfo()
            battery_info.voltage = voltage  # Volts
            battery_info.current = current  # Amps
            battery_info.temperature = temperature  # Kelvin
            battery_info.state_of_charge_pct = int(state_of_charge )  # Convert to percentage (0-100)
            self.logger.log_sent_message(
                'BatteryInfo',
                data={
                    'voltage': voltage,
                    'current': current,
                    'temperature': temperature,
                    'state_of_charge': state_of_charge
                }
            )
            
            return battery_info
            
        except Exception as e:
            self.logger.log_error(f"Error creating BatteryInfo message: {e}")
            return None

    def decode_battery_info(self, message_obj):
        """Decode BatteryInfo message from the decoded object"""
        try:
            return {
                'voltage': getattr(message_obj, 'voltage', None),
                'current': getattr(message_obj, 'current', None),
                'temperature': getattr(message_obj, 'temperature', None),
                'state_of_charge_pct': getattr(message_obj, 'state_of_charge_pct', None),
                'model_name': getattr(message_obj, 'model_name', ''),
                'remaining_capacity_ah': getattr(message_obj, 'remaining_capacity_ah', None),
                'status_flags': getattr(message_obj, 'status_flags', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding BatteryInfo: {e}")
            return None
    
    def create_static_temperature(self, temperature):
        """Create a StaticTemperature broadcast message"""
        try:
            temp_msg = dronecan.uavcan.equipment.air_data.StaticTemperature()
            temp_msg.static_temperature = temperature  # Kelvin
            temp_msg.static_temperature_variance = 0.1  # Default variance
            
            self.logger.log_sent_message(
                'StaticTemperature',
                data={'temperature': temperature}
            )
            return temp_msg
        except Exception as e:
            self.logger.log_error(f"Error creating StaticTemperature: {e}")
            return None
    
    def create_device_temperature(self, temperature):
        """Create a device Temperature broadcast message"""
        try:
            temp_msg = dronecan.uavcan.equipment.device.Temperature()
            temp_msg.temperature= temperature  # Kelvin
            #temp_msg.device_id = device_id  # Default variance
            
            self.logger.log_sent_message(
                'Device Temperature',
                data={'temperature': temperature}
            )
            return temp_msg
        except Exception as e:
            self.logger.log_error(f"Error creating device Temperature: {e}")
            return None

    def create_static_pressure(self, pressure):
        """Create a StaticPressure broadcast message"""
        try:
            pressure_msg = dronecan.uavcan.equipment.air_data.StaticPressure()
            pressure_msg.static_pressure = pressure  # Pascal
            pressure_msg.static_pressure_variance=10.0  # Default variance
            self.logger.log_sent_message(
                'StaticPressure',
                data={'pressure': pressure}
            )
            return pressure_msg
        except Exception as e:
            self.logger.log_error(f"Error creating Static Pressure: {e}")
            return None

    def create_raw_air_data(self, static_pressure, differential_pressure, static_pressure_sensor_temperature, 
                        differential_pressure_sensor_temperature, static_air_temperature, pitot_temperature):
        """Create a RawAirData broadcast message"""
        self.logger.log_sent_message(
                'RawAirData',
                data={
                    'static_pressure': static_pressure,
                    'differential_pressure': differential_pressure,
                    'static_pressure_sensor_temp': static_pressure_sensor_temperature,
                    'differential_pressure_sensor_temp': differential_pressure_sensor_temperature,
                    'static_air_temp': static_air_temperature,
                    'pitot_temp': pitot_temperature
                }
            )
        try:
            air_data_msg = dronecan.uavcan.equipment.air_data.RawAirData()
            air_data_msg.static_pressure                  = static_pressure
            air_data_msg.differential_pressure            = differential_pressure
            air_data_msg.static_pressure_sensor_temperature           = static_pressure_sensor_temperature
            air_data_msg.differential_pressure_sensor_temperature     = differential_pressure_sensor_temperature
            air_data_msg.static_air_temperature           = static_air_temperature
            air_data_msg.pitot_temperature                = pitot_temperature
            
            self.logger.log_sent_message(
                'RawAirData',
                data={
                    'static_pressure': static_pressure,
                    'differential_pressure': differential_pressure,
                    'static_pressure_sensor_temp': static_pressure_sensor_temperature,
                    'differential_pressure_sensor_temp': differential_pressure_sensor_temperature,
                    'static_air_temp': static_air_temperature,
                    'pitot_temp': pitot_temperature
                }
            )
            return air_data_msg
        except Exception as e:
            self.logger.log_error(f"Error creating RawAirData: {e}")
            return None

    def create_sideslip(self, sideslip_angle):
        """Create a Sideslip broadcast message"""
        try:
            sideslip_msg = dronecan.uavcan.equipment.air_data.Sideslip()
            sideslip_msg.sideslip_angle = sideslip_angle  # Radians
            sideslip_msg.sideslip_angle_variance = 0.01
            
            self.logger.log_sent_message(
                'Sideslip',
                data={'sideslip_angle': sideslip_angle}
            )
            return sideslip_msg
        except Exception as e:
            self.logger.log_error(f"Error creating Sideslip: {e}")
            return None

    def create_angle_of_attack(self, angle_of_attack):
        """Create an AngleOfAttack broadcast message"""
        try:
            aoa_msg = dronecan.uavcan.equipment.air_data.AngleOfAttack()
            aoa_msg.aoa              = angle_of_attack  # Radians
            aoa_msg.aoa_variance     = 0.01
            
            self.logger.log_sent_message(
                'AngleOfAttack',
                data={'angle_of_attack': angle_of_attack}
            )
            return aoa_msg
        except Exception as e:
            self.logger.log_error(f"Error creating AngleOfAttack: {e}")
            return None

    def create_indicated_airspeed(self, indicated_airspeed):
        """Create an IndicatedAirspeed broadcast message"""
        try:
            ias_msg = dronecan.uavcan.equipment.air_data.IndicatedAirspeed()
            ias_msg.indicated_airspeed = indicated_airspeed  # m/s
            ias_msg.indicated_airspeed_variance = 0.1
            
            self.logger.log_sent_message(
                'IndicatedAirspeed',
                data={'indicated_airspeed': indicated_airspeed}
            )
            return ias_msg
        except Exception as e:
            self.logger.log_error(f"Error creating IndicatedAirspeed: {e}")
            return None

    def create_true_airspeed(self, true_airspeed):
        """Create a TrueAirspeed broadcast message"""
        try:
            tas_msg = dronecan.uavcan.equipment.air_data.TrueAirspeed()
            tas_msg.true_airspeed = true_airspeed  # m/s
            tas_msg.true_airspeed_variance = 0.1
            
            self.logger.log_sent_message(
                'TrueAirspeed',
                data={'true_airspeed': true_airspeed}
            )
            return tas_msg
        except Exception as e:
            self.logger.log_error(f"Error creating TrueAirspeed: {e}")
            return None
    

    def create_camera_gimbal_status(self, gimbal_id, mode):
        try:
            tas_msg = dronecan.uavcan.equipment.camera_gimbal.Status()
            tas_msg.gimbal_id = int(gimbal_id)
            
            # Map GUI mode (0,1,2,3) to the correct enum value directly to the status message
            if isinstance(mode, int):
                if mode == 0:
                    tas_msg.mode = dronecan.uavcan.equipment.camera_gimbal.Status.MODE_IDLE
                elif mode == 1:
                    tas_msg.mode = dronecan.uavcan.equipment.camera_gimbal.Status.MODE_STABILIZED
                elif mode == 2:
                    tas_msg.mode = dronecan.uavcan.equipment.camera_gimbal.Status.MODE_FOLLOW
                elif mode == 3:
                    tas_msg.mode = dronecan.uavcan.equipment.camera_gimbal.Status.MODE_POINTING
                else:
                    tas_msg.mode = dronecan.uavcan.equipment.camera_gimbal.Status.MODE_IDLE  # default
            else:
                # If mode is already the correct enum type, use it directly
                tas_msg.mode = mode

            self.logger.log_sent_message(
                'create_camera_gimbal_status',
                data={
                    'gimbal_id': gimbal_id,
                    'mode': mode,               # for logging, keep as int
                }
            )
            return tas_msg

        except Exception as e:
            self.logger.log_error(f"Error creating create_camera_gimbal_status: {e}")
            return None

    def create_raw_imu(self, accelerometer, gyroscope):
        """Create a RawIMU broadcast message"""
        try:
            imu_msg = dronecan.uavcan.equipment.ahrs.RawIMU()
            
            # Set accelerometer readings (m/s²)
            imu_msg.accelerometer_latest = [float(x) for x in accelerometer]
            # Set gyroscope readings (rad/s)
            imu_msg.rate_gyro_latest = [float(x) for x in gyroscope]            
            self.logger.log_sent_message(
                'RawIMU',
                data={
                    'accelerometer': accelerometer,
                    'gyroscope': gyroscope,
                }
            )
            return imu_msg
        except Exception as e:
            self.logger.log_error(f"Error creating RawIMU: {e}")
            return None

    def create_magnetic_field_strength(self, magnetic_field):
        """Create a MagneticFieldStrength broadcast message"""
        try:
            mag_msg = dronecan.uavcan.equipment.ahrs.MagneticFieldStrength()
            mag_msg.magnetic_field_ga = [float(x) for x in magnetic_field] 
            self.logger.log_sent_message(
                'MagneticFieldStrength',
                data={'magnetic_field': magnetic_field}
            )
            return mag_msg
        except Exception as e:
            self.logger.log_error(f"Error creating MagneticFieldStrength: {e}")
            return None

    def create_magnetic_field_strength2(self, magnetic_field):
        """Create a MagneticFieldStrength2 broadcast message"""
        try:
            mag_msg = dronecan.uavcan.equipment.ahrs.MagneticFieldStrength2()
            mag_msg.magnetic_field_ga = [float(x) for x in magnetic_field]
            self.logger.log_sent_message(
                'MagneticFieldStrength2',
                data={'magnetic_field': magnetic_field}
            )
            return mag_msg
        except Exception as e:
            self.logger.log_error(f"Error creating MagneticFieldStrength2: {e}")
            return None

    def create_ahrs_solution(self, orientation):
        """Create an AHRS_Solution broadcast message"""
        try:
            ahrs_msg = dronecan.uavcan.equipment.ahrs.Solution()
            
            # Set orientation (quaternion or Euler angles)
            if orientation and len(orientation) == 4:
                ahrs_msg.orientation_xyzw = [float(x) for x in orientation]
            self.logger.log_sent_message(
                'AHRS_Solution',
                data={
                    'orientation': orientation
                    # 'angular_velocity': angular_velocity,
                    # 'linear_acceleration': linear_acceleration
                }
            )
            return ahrs_msg
        except Exception as e:
            self.logger.log_error(f"Error creating AHRS_Solution: {e}")
            return None

    def create_actuator_status(self, actuator_id, position, force, speed):
        """Create an ActuatorStatus broadcast message"""
        try:
            actuator_msg = dronecan.uavcan.equipment.actuator.Status()
            actuator_msg.actuator_id = actuator_id
            actuator_msg.position = position
            actuator_msg.force = force
            actuator_msg.speed = speed
           
            self.logger.log_sent_message(
                'ActuatorStatus',
                data={
                    'actuator_id': actuator_id,
                    'position': position,
                    'force': force,
                    'speed': speed
                }
            )
            return actuator_msg
        except Exception as e:
            self.logger.log_error(f"Error creating ActuatorStatus: {e}")
    
    def create_beacon_status(self, bmode, tx_link_info, rx_link_info, local_lora_info=None, local_gnss_info=None, remote_lora_info=None, remote_gnss_info=None):
        try:
            status_msg = dronecan.uavcan.equipment.beacon.Status()
            status_msg.bmode = bmode
            status_msg.tx_link_info = tx_link_info
            status_msg.rx_link_info = rx_link_info
            if local_lora_info:
                status_msg.local_lora_info = local_lora_info
            if local_gnss_info:
                status_msg.local_board_gnss_info = local_gnss_info
            if remote_lora_info:
                status_msg.remote_lora_info = remote_lora_info
            if remote_gnss_info:
                status_msg.remote_board_gnss_info = remote_gnss_info   
            self.logger.log_sent_message(
                'Status',
                data={
                    'bmode': bmode,
                    'tx_link_info': tx_link_info,
                    'rx_link_info': rx_link_info,
                    'local_lora_info': local_lora_info,
                    'local_gnss_info': local_gnss_info,
                    'remote_lora_info': remote_lora_info,
                    'remote_gnss_info': remote_gnss_info
                }
            )
            return status_msg
        except ImportError as e:
             self.logger.log_error(f"Failed to import Status message: {e}")
             return None
        except Exception as e:
            self.logger.log_error(f"Error creating Status message: {e}")
            return None

    def create_lora_info(self, frames_tx=0, frames_rx=0, rssi=0, snr=0):
        """Create a LoraInfo structure"""
        try:
            # Import the specific message type
            from dronecan.uavcan.equipment.beacon import LoraInfo
            lora_info = LoraInfo()
            lora_info.frames_tx = frames_tx
            lora_info.frames_rx = frames_rx
            lora_info.RSSI = rssi
            lora_info.SNR = snr
            return lora_info
        except ImportError as e:
            self.logger.log_error(f"Failed to import LoraInfo: {e}")
            return None
        except Exception as e:
            self.logger.log_error(f"Error creating LoraInfo: {e}")
            return None

    def create_gnss_info(self, longitude_deg_le8=0, latitude_deg_le8=0, sats_used=0, gnss_status=0):
        """Create a GnssInfo structure"""
        try:
            # Import the specific message type
            from dronecan.uavcan.equipment.beacon import GnssInfo
            gnss_info = GnssInfo()
            gnss_info.longitude_deg_le8 = longitude_deg_le8
            gnss_info.latitude_deg_le8 = latitude_deg_le8
            gnss_info.sats_used = sats_used
            gnss_info.GNSS_status = gnss_status
            return gnss_info
        except ImportError as e:
            self.logger.log_error(f"Failed to import GnssInfo: {e}")
            return None
        except Exception as e:
            self.logger.log_error(f"Error creating GnssInfo: {e}")
            return None

    def decode_beacon_status(self, transfer, message_obj):
        """
        Decode Beacon Status message with improved error handling and field validation
        """
        from beacon_dronecan_messages import Status
        try:
            status_message =transfer.payload
            decoded_data = {
                'Bmode': status_message.Bmode,
                'TxLinkInfo': status_message.TxLinkInfo,
                'RxLinkInfo': status_message.RxLinkInfo,
                'LocalLoraInfo': {
                    'frames_tx': status_message.LocalLoraInfo.frames_tx,
                    'frames_rx': status_message.LocalLoraInfo.frames_rx,
                    'RSSI': status_message.LocalLoraInfo.RSSI,
                    'SNR': status_message.LocalLoraInfo.SNR,
                },
                'LocalGnssInfo': {
                    'longitude_deg': status_message.LocalGnssInfo.longitude_deg_1e8 ,
                    'latitude_deg': status_message.LocalGnssInfo.latitude_deg_1e8 ,
                    'sats_used': status_message.LocalGnssInfo.sats_used,
                    'GNSS_status': status_message.LocalGnssInfo.GNSS_status,
                },
                'LocalBoardGnssInfo': {
                    'longitude_deg': status_message.LocalBoardGnssInfo.longitude_deg_1e8 ,
                    'latitude_deg': status_message.LocalBoardGnssInfo.latitude_deg_1e8 ,
                    'sats_used': status_message.LocalBoardGnssInfo.sats_used,
                    'GNSS_status': status_message.LocalBoardGnssInfo.GNSS_status,
                },
                'RemoteLoraInfo': {
                    'frames_tx': status_message.RemoteLoraInfo.frames_tx,
                    'frames_rx': status_message.RemoteLoraInfo.frames_rx,
                    'RSSI': status_message.RemoteLoraInfo.RSSI,
                    'SNR': status_message.RemoteLoraInfo.SNR,
                },
                'RemoteGnssInfo': {
                    'longitude_deg': status_message.RemoteGnssInfo.longitude_deg_1e8 ,
                    'latitude_deg': status_message.RemoteGnssInfo.latitude_deg_1e8 ,
                    'sats_used': status_message.RemoteGnssInfo.sats_used,
                    'GNSS_status': status_message.RemoteGnssInfo.GNSS_status,
                },
                'RemoteBoardGnssInfo': {
                    'longitude_deg': status_message.RemoteBoardGnssInfo.longitude_deg_1e8 ,
                    'latitude_deg': status_message.RemoteBoardGnssInfo.latitude_deg_1e8 ,
                    'sats_used': status_message.RemoteBoardGnssInfo.sats_used,
                    'GNSS_status': status_message.RemoteBoardGnssInfo.GNSS_status,
                },
            }
            return decoded_data         
           
            # ... and so on for all fields


            # # Validate basic fields first
            # basic_fields = {
            #     'bmode': getattr(msg, 'bmode', None),
            #     'tx_link_info': getattr(msg, 'tx_link_info', None),
            #     'rx_link_info': getattr(msg, 'rx_link_info', None)
            # }
            
            # if all(v is None for v in basic_fields.values()):
            #     self.logger.log_error("Beacon Status decode: all basic fields are None")
            #     return None

            # # Build the decoded dictionary with nested objects
            # decoded_data = {
            #     **basic_fields,
            #     'local_lora_info': None,
            #     'local_board_gnss_info': None,
            #     'local_gnss_info': None,
            #     'remote_lora_info': None,
            #     'remote_board_gnss_info': None,
            #     'remote_gnss_info': None
            # }

            # # Safely decode nested objects
            # try:
            #     decoded_data['local_lora_info'] = self.decode_lora_info(
            #         getattr(msg, 'local_lora_info', None)
            #     )
            # except Exception as e:
            #     self.logger.log_warning(f"Error decoding local_lora_info: {e}")

            # try:
            #     # Try both field names for GNSS info
            #     local_gnss = getattr(msg, 'local_board_gnss_info', None)
            #     if local_gnss is not None:
            #         decoded_data['local_board_gnss_info'] = self.decode_gnss_info(local_gnss)
            #     else:
            #         local_gnss = getattr(msg, 'local_gnss_info', None)
            #         if local_gnss is not None:
            #             decoded_data['local_gnss_info'] = self.decode_gnss_info(local_gnss)
            # except Exception as e:
            #     self.logger.log_warning(f"Error decoding local GNSS info: {e}")

            # try:
            #     decoded_data['remote_lora_info'] = self.decode_lora_info(
            #         getattr(msg, 'remote_lora_info', None)
            #     )
            # except Exception as e:
            #     self.logger.log_warning(f"Error decoding remote_lora_info: {e}")

            # try:
            #     # Try both field names for remote GNSS info
            #     remote_gnss = getattr(msg, 'remote_board_gnss_info', None)
            #     if remote_gnss is not None:
            #         decoded_data['remote_board_gnss_info'] = self.decode_gnss_info(remote_gnss)
            #     else:
            #         remote_gnss = getattr(msg, 'remote_gnss_info', None)
            #         if remote_gnss is not None:
            #             decoded_data['remote_gnss_info'] = self.decode_gnss_info(remote_gnss)
            # except Exception as e:
            #     self.logger.log_warning(f"Error decoding remote GNSS info: {e}")

            # # Verify we have at least some valid data
            # if all(v is None for v in decoded_data.values()):
            #     self.logger.log_error("Beacon Status decode: no valid data decoded")
            #     return None

            # self.logger.log_app_event("Successfully decoded Beacon Status message")
            # return decoded_data

        except Exception as e:
            self.logger.log_error(f"Error decoding Beacon Status: {e}")
            return None
    

    def decode_lora_info(self, lora_info_obj):
        """
        Decode LoraInfo structure with improved error handling
        """
        if lora_info_obj is None:
            return None

        try:
            decoded = {}
            # Handle each field individually to prevent one bad field from failing all
            try:
                decoded['frames_tx'] = getattr(lora_info_obj, 'frames_tx', None)
            except Exception:
                decoded['frames_tx'] = None
                
            try:
                decoded['frames_rx'] = getattr(lora_info_obj, 'frames_rx', None)
            except Exception:
                decoded['frames_rx'] = None

            try:
                # Try uppercase first, then lowercase
                decoded['rssi'] = getattr(lora_info_obj, 'RSSI', 
                                        getattr(lora_info_obj, 'rssi', None))
            except Exception:
                decoded['rssi'] = None

            try:
                decoded['snr'] = getattr(lora_info_obj, 'SNR',
                                       getattr(lora_info_obj, 'snr', None))
            except Exception:
                decoded['snr'] = None

            # Return None if all fields are None
            if all(v is None for v in decoded.values()):
                return None
                
            return decoded
        except Exception as e:
            self.logger.log_error(f"Error decoding LoraInfo: {e}")
            return None
    
    def decode_gnss_info(self, gnss_info_obj):
        """Decode GnssInfo structure"""
        if gnss_info_obj is None:
            return None
        try:
            # Support both _1e8 (typical) and _le8 naming and convert to degrees
            lon_raw = (getattr(gnss_info_obj, 'longitude_deg_1e8', None)
                       if hasattr(gnss_info_obj, 'longitude_deg_1e8')
                       else getattr(gnss_info_obj, 'longitude_deg_le8', None))
            lat_raw = (getattr(gnss_info_obj, 'latitude_deg_1e8', None)
                       if hasattr(gnss_info_obj, 'latitude_deg_1e8')
                       else getattr(gnss_info_obj, 'latitude_deg_le8', None))

            def to_deg(v):
                if v is None:
                    return None
                try:
                    return float(v) / 1e8
                except Exception:
                    return v

            return {
                'longitude_deg': to_deg(lon_raw),
                'latitude_deg': to_deg(lat_raw),
                'sats_used': getattr(gnss_info_obj, 'sats_used', None),
                'gnss_status': getattr(gnss_info_obj, 'GNSS_status', getattr(gnss_info_obj, 'status', None)),
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding GnssInfo: {e}")
            return None
            
    
    def dronecan_to_serializable(self, obj):
        """Convert DroneCAN objects to JSON-serializable formats"""
        if obj is None:
            return None
            
        # Handle DroneCAN-specific types
        if hasattr(obj, '__dict__'):
            result = {}
            for key, value in obj.__dict__.items():
                # Skip private attributes
                if key.startswith('_'):
                    continue
                result[key] = self.dronecan_to_serializable(value)
            return result
        
        # Handle ArrayValue and other special DroneCAN types
        if hasattr(obj, '_type') and hasattr(obj, 'value'):
            # This is likely a DroneCAN primitive value (IntegerValue, FloatValue, etc.)
            return self.dronecan_to_serializable(obj.value)
        
        # Handle lists, tuples, and other iterables
        if isinstance(obj, (list, tuple, set)):
            return [self.dronecan_to_serializable(item) for item in obj]
        
        # Handle dictionaries
        if isinstance(obj, dict):
            return {key: self.dronecan_to_serializable(value) for key, value in obj.items()}
        
        # Handle bytes
        if isinstance(obj, bytes):
            return obj.hex()
        
        # Handle numpy arrays and other array-like objects
        if hasattr(obj, 'tolist'):
            try:
                return obj.tolist()
            except:
                pass
        
        # Handle basic Python types that are already JSON-serializable
        if isinstance(obj, (str, int, float, bool)):
            return obj
        
        # For any other type, try to convert to string
        try:
            return str(obj)
        except:
            return repr(obj)        
           
    def get_message_type_by_id(self, data_type_id):
        """Get message type name by data type ID"""
        for msg_type, info in self.supported_messages.items():
            if info['id'] == data_type_id:
                return msg_type
        return None
    
    def decode_node_status(self, message_obj):
        """Decode NodeStatus message from the decoded object"""
        try:
            return {
                'uptime_sec': getattr(message_obj, 'uptime_sec', None),
                'health': getattr(message_obj, 'health', None),
                'mode': getattr(message_obj, 'mode', None),
                'sub_mode':getattr(message_obj, 'sub_mode', None),
                'vendor_specific_status_code': getattr(message_obj, 'vendor_specific_status_code', None)             
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding NodeStatus: {e}")
            return None
        
    def decode_power_circuit_status(self, message_obj):
        """Decode PowerCircuitStatus message from the decoded object"""
        try:
            return {
                'circuit_id': getattr(message_obj, 'circuit_id', None),
                'voltage': getattr(message_obj, 'voltage', None),
                'current': getattr(message_obj, 'current', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding NodeStatus: {e}")
            return None
    
    def decode_gnss_fix(self, message_obj):
        """Decode GNSS Fix2 message from the decoded object"""
        try:
            return {
                'latitude_deg': getattr(message_obj, 'latitude_deg_1e8', None) / 1e8 if hasattr(message_obj, 'latitude_deg_1e8') else None,
                'longitude_deg': getattr(message_obj, 'longitude_deg_1e8', None) / 1e8 if hasattr(message_obj, 'longitude_deg_1e8') else None,
                'altitude_m': getattr(message_obj, 'height_ellipsoid_mm', None) / 1000.0 if hasattr(message_obj, 'height_ellipsoid_mm') else None,
                'sats_used': getattr(message_obj, 'sats_used', None),
                'status': getattr(message_obj, 'status', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding GNSS Fix: {e}")
            return None
    def decode_camera_gimbal_status (self, message_obj):
        try:
            return {
            'gimbal_id': getattr(message_obj, 'gimbal_id')  if hasattr(message_obj, 'gimbal_id')  else None,
            'mode': getattr(message_obj, 'mode') if hasattr(message_obj, 'mode') else None,
            'orientation': getattr(message_obj, 'orientation') if hasattr(message_obj, 'orientation') else None,
        }
        except Exception as e:
            self.logger.log_error(f"Error decoding camera_gimbal_status: {e}")
            return None

    def decode_static_temperature(self, message_obj):
        """Decode StaticTemperature message"""
        try:
            return {
                'static_temperature': getattr(message_obj, 'static_temperature', None),
                'static_temperature_variance': getattr(message_obj, 'static_temperature_variance', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding StaticTemperature: {e}")
            return None
    
    def decode_device_temperature(self, message_obj):
        """Decode DeviceTemperature message (uavcan.equipment.device.Temperature)"""
        try:
            return {
                'device_id': getattr(message_obj, 'device_id', None),
                'temperature': getattr(message_obj, 'temperature', None),  
                'error_flags': getattr(message_obj, 'error_flags', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding DeviceTemperature: {e}")
            return None

    def decode_static_pressure(self, message_obj):
        """Decode StaticPressure message"""
        try:
            return {
                'static_pressure': getattr(message_obj, 'static_pressure', None),
                'static_pressure_variance': getattr(message_obj, 'static_pressure_variance', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding Static Pressure: {e}")
            return None

    def decode_raw_air_data(self, message_obj):
        """Decode RawAirData message"""
        try:
            return {
                'static_pressure': getattr(message_obj, 'static_pressure', None),
                'differential_pressure': getattr(message_obj, 'differential_pressure', None),
                'static_pressure_sensor_temperature': getattr(message_obj, 'static_pressure_sensor_temperature', None),
                'differential_pressure_sensor_temperature': getattr(message_obj, 'differential_pressure_sensor_temperature', None),
                'static_air_temperature': getattr(message_obj, 'static_air_temperature', None),
                'pitot_temperature': getattr(message_obj, 'pitot_temperature', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding RawAirData: {e}")
            return None

    def decode_sideslip(self, message_obj):
        """Decode Sideslip message"""
        try:
            return {
                'sideslip_angle': getattr(message_obj, 'sideslip_angle', None),
                'sideslip_angle_variance': getattr(message_obj, 'sideslip_angle_variance', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding Sideslip: {e}")
            return None

    def decode_angle_of_attack(self, message_obj):
        """Decode AngleOfAttack message"""
        try:
            return {
                'angle_of_attack': getattr(message_obj, 'aoa', None),
                'angle_of_attack_variance': getattr(message_obj,'aoa_variance', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding AngleOfAttack: {e}")
            return None

    def decode_indicated_airspeed(self, message_obj):
        """Decode IndicatedAirspeed message"""
        try:
            return {
                'indicated_airspeed': getattr(message_obj, 'indicated_airspeed', None),
                'indicated_airspeed_variance': getattr(message_obj, 'indicated_airspeed_variance', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding IndicatedAirspeed: {e}")
            return None

    def decode_true_airspeed(self, message_obj):
        """Decode TrueAirspeed message"""
        try:
            return {
                'true_airspeed': getattr(message_obj, 'true_airspeed', None),
                'true_airspeed_variance': getattr(message_obj, 'true_airspeed_variance', None)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding TrueAirspeed: {e}")
            return None

    def decode_raw_imu(self, message_obj):
        """Decode RawIMU message"""
        try:
            return {
                'accelerometer': list(getattr(message_obj, 'accelerometer_latest', [])),
                'gyroscope': list(getattr(message_obj, 'rate_gyro_latest', []))       
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding RawIMU: {e}")
            return None

    def decode_magnetic_field_strength(self, message_obj):
        """Decode MagneticFieldStrength message"""
        try:
            return {
                'magnetic_field': list(getattr(message_obj, 'magnetic_field_ga', [])),
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding MagneticFieldStrength: {e}")
            return None

    def decode_magnetic_field_strength2(self, message_obj):
        """Decode MagneticFieldStrength2 message"""
        try:
            return {
                'magnetic_field': list(getattr(message_obj, 'magnetic_field_ga', [])),
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding MagneticFieldStrength2: {e}")
            return None

    def decode_ahrs_solution(self, message_obj):
        """Decode AHRS_Solution message"""
        try:
            return {
                'orientation_xyzw': list(getattr(message_obj, 'orientation_xyzw', [])),
                # 'angular_velocity': list(getattr(message_obj, 'angular_velocity', [])),
                # 'linear_acceleration': list(getattr(message_obj, 'linear_acceleration', [])),
                # 'orientation_covariance': list(getattr(message_obj, 'orientation_covariance', [])),
                # 'angular_velocity_covariance': list(getattr(message_obj, 'angular_velocity_covariance', [])),
                # 'linear_acceleration_covariance': list(getattr(message_obj, 'linear_acceleration_covariance', []))
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding AHRS_Solution: {e}")
            return None

    def decode_actuator_status(self, message_obj):
        """Decode ActuatorStatus message"""
        try:
            return {
                'actuator_id': getattr(message_obj, 'actuator_id', None),
                'position': getattr(message_obj, 'position', None),
                'force': getattr(message_obj, 'force', None),
                'speed': getattr(message_obj, 'speed', None),      
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding ActuatorStatus: {e}")
            return None
    def decode_panic(self, message_obj):
        try:
            # Extract reason_text (list of uint8)
            reason_bytes = getattr(message_obj, 'reason_text', [])
            # Convert bytes to string
            reason_text = ''.join(chr(b) for b in reason_bytes)
            return {
                'reason_text': reason_text,
                'min_messages': getattr(message_obj, 'MIN_MESSAGES', 3),
                'max_interval_ms': getattr(message_obj, 'MAX_INTERVAL_MS', 500)
            }
        except Exception as e:
            self.logger.log_error(f"Error decoding Panic message: {e}")
            return None
    
    def parse_equipment_status(self, decoded_data, message_type):
        """Parse equipment-specific status data"""
        equipment_data = {}
        
        if message_type == 'Status' and decoded_data:
            equipment_data.update(self._parse_beacon_equipment(decoded_data))
            
        elif message_type == 'NodeStatus' and decoded_data:
            equipment_data.update(self._parse_node_equipment(decoded_data))
            
        elif message_type == 'PowerCircuitStatus' and decoded_data:
            equipment_data.update(self._parse_power_equipment(decoded_data))
            
        elif message_type in ['GNSSFix', 'GNSSFix2'] and decoded_data:
            equipment_data.update(self._parse_gnss_equipment(decoded_data, message_type))
            
        elif message_type == 'BatteryInfo' and decoded_data:
            equipment_data.update(self._parse_battery_equipment(decoded_data))
            
        elif message_type == 'DeviceTemperature' and decoded_data:
            equipment_data.update(self._parse_temperature_equipment(decoded_data))
            
        elif message_type == 'StaticTemperature' and decoded_data:
            equipment_data.update(self._parse_static_temperature_equipment(decoded_data))
            
        elif message_type == 'StaticPressure' and decoded_data:
            equipment_data.update(self._parse_static_pressure_equipment(decoded_data))
            
        elif message_type == 'RawAirData' and decoded_data:
            equipment_data.update(self._parse_raw_air_equipment(decoded_data))
            
        elif message_type == 'RawIMU' and decoded_data:
            equipment_data.update(self._parse_imu_equipment(decoded_data))
            
        elif message_type == 'AHRS_Solution' and decoded_data:
            equipment_data.update(self._parse_ahrs_equipment(decoded_data))
            
        elif message_type == 'ActuatorStatus' and decoded_data:
            equipment_data.update(self._parse_actuator_equipment(decoded_data))
            
        elif message_type == 'CameraGimbalStatus' and decoded_data:
            equipment_data.update(self._parse_gimbal_equipment(decoded_data))
            
        elif message_type == 'Panic' and decoded_data:
            equipment_data.update(self._parse_panic_equipment(decoded_data))
            
        return equipment_data
        
    def _parse_beacon_equipment(self, data):
        """Parse beacon equipment status"""
        equipment = {}
        
        # LoRa equipment
        if 'LocalLoraInfo' in data:
            lora = data['LocalLoraInfo']
            equipment['local_lora'] = {
                'tx_count': lora.get('frames_tx', 0),
                'rx_count': lora.get('frames_rx', 0),
                'rssi': lora.get('RSSI', 0),
                'snr': lora.get('SNR', 0)
            }
            
        if 'RemoteLoraInfo' in data:
            lora = data['RemoteLoraInfo']
            equipment['remote_lora'] = {
                'tx_count': lora.get('frames_tx', 0),
                'rx_count': lora.get('frames_rx', 0),
                'rssi': lora.get('RSSI', 0),
                'snr': lora.get('SNR', 0)
            }
            
        # GNSS equipment
        if 'LocalGnssInfo' in data:
            gnss = data['LocalGnssInfo']
            equipment['local_gnss'] = {
                'fix': gnss.get('GNSS_status', 0) in [1, 2],
                'satellites': gnss.get('sats_used', 0),
                'latitude': gnss.get('latitude_deg_1e8', 0) / 1e8,
                'longitude': gnss.get('longitude_deg_1e8', 0) / 1e8
            }
            
        if 'RemoteGnssInfo' in data:
            gnss = data['RemoteGnssInfo']
            equipment['remote_gnss'] = {
                'fix': gnss.get('GNSS_status', 0) in [1, 2],
                'satellites': gnss.get('sats_used', 0),
                'latitude': gnss.get('latitude_deg_1e8', 0) / 1e8,
                'longitude': gnss.get('longitude_deg_1e8', 0) / 1e8
            }
            
        # Mode equipment
        equipment['beacon_mode'] = {
            'mode': data.get('Bmode', 0),
            'tx_link_info': data.get('TxLinkInfo', 0),
            'rx_link_info': data.get('RxLinkInfo', 0)
        }
        
        return equipment
        
    def _parse_node_equipment(self, data):
        """Parse node equipment status"""
        return {
            'node_status': {
                'uptime': data.get('uptime_sec', 0),
                'health': data.get('health', 0),
                'mode': data.get('mode', 4),
                'vendor_status': data.get('vendor_specific_status_code', 0)
            }
        }
        
    def _parse_power_equipment(self, data):
        """Parse power circuit equipment"""
        circuit_id = data.get('circuit_id', 0)
        return {
            f'power_circuit_{circuit_id}': {
                'voltage': data.get('voltage', 0),
                'current': data.get('current', 0),
                'error_flags': data.get('error_flags', 0),
                'status': self._get_circuit_status(data.get('error_flags', 0))
            }
        }
        
    def _parse_gnss_equipment(self, data, msg_type):
        """Parse GNSS equipment"""
        return {
            'gnss': {
                'fix': data.get('status', 0) in [2, 3],
                'satellites': data.get('sats_used', 0),
                'latitude': data.get('latitude_deg', 0) / 1e8 if data.get('latitude_deg') else 0,
                'longitude': data.get('longitude_deg', 0) / 1e8 if data.get('longitude_deg') else 0,
                'altitude': data.get('altitude', 0) if msg_type == 'GNSSFix2' else data.get('height_msl', 0)
            }
        }
        
    def _parse_battery_equipment(self, data):
        """Parse battery equipment"""
        return {
            'battery': {
                'voltage': data.get('voltage', 0),
                'current': data.get('current', 0),
                'temperature': data.get('temperature', 0),
                'state_of_charge': data.get('state_of_charge_pct', 0),
                'status_flags': data.get('status_flags', 0)
            }
        }
        
    def _parse_temperature_equipment(self, data):
        """Parse temperature equipment"""
        return {
            'temperature': {
                'device_id': data.get('device_id', 0),
                'temperature': data.get('temperature', 0),
                'error_flags': data.get('error_flags', 0)
            }
        }
        
    
    def _get_circuit_status(self, error_flags):
        """Get circuit status string"""
        if error_flags == 0:
            return "Normal"
        status = []
        if error_flags & 1: status.append("Overvoltage")
        if error_flags & 2: status.append("Undervoltage") 
        if error_flags & 4: status.append("Overcurrent")
        if error_flags & 8: status.append("Undercurrent")
        return ", ".join(status) if status else "Error"
# [file content end]

# Example usage
if __name__ == "__main__":
    # Test the message handler
    logger = DroneCANLogger()
    handler = DroneCANMessageHandler(logger)
    
    # Test message creation
    node_status = handler.create_node_status_broadcast(12345, health=0, mode=3)
    if node_status:
        print("Created NodeStatus message")
    
    power_status = handler.create_power_circuit_status(7420, 7.5, 0.25)
    if power_status:
        print("Created PowerCircuitStatus message")
    
    gnss_fix = handler.create_gnss_fix_v1(37.7749, -122.4194, 100, 8, 3)
    if gnss_fix:
        print("Created GNSS Fix message")
    
    # Test custom beacon status (should work after DSDL load)
    local_lora = handler.create_lora_info(10, 5, -80, 10.5)
    local_gnss = handler.create_gnss_info(1234567890, 9876543210, 12, 3)
    status = handler.create_beacon_status(1, 100, 200, local_lora, local_gnss)
    if status:
        print("Created Beacon Status message")
        decoded = handler.decode_beacon_status(status)
        print("Decoded:", decoded)
        
    # Test request creation
    get_info_req, target_id = handler.create_get_node_info_request(127)
    if get_info_req:
        print(f"Created GetNodeInfo request for node {target_id}")
    
    logger.close()