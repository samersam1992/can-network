import os
os.environ['DRONECAN_DISABLE_SUBPROCESS_FALLBACK'] = '1'
import serial
import dronecan
import time
import threading
import collections
from dronecan_logger import DroneCANLogger
from dronecan_message_handler import DroneCANMessageHandler
import logging
class DroneCANCommModule:
    def __init__(self, port, baudrate=2000000, logger=None):
        self.port = port
        self.baudrate = baudrate
        self.can_bitrate = 1000000
        self.bus_number = 1
        self.node_id = 25  # Default node ID
        self.ser = None
        self.node = None
        self.rx_queue = collections.deque()
        self.tx_queue = collections.deque()
        self.running = False
        self.rx_thread = None
        self.tx_thread = None
        
        self.logger = logger or DroneCANLogger()
        self.message_handler = DroneCANMessageHandler(self.logger)
        self.message_callbacks = []

        # Periodic broadcasting
        self.periodic_broadcast_enabled = False
        self.periodic_broadcast_interval = 1.0  # seconds
        self.periodic_broadcast_thread = None
        self.periodic_broadcast_running = False

        self.param_response_queue = collections.deque()
        self.param_callbacks = {}  # {index: callback}
        self.firmware_transfer_active = False
        self.firmware_data = None
        self.firmware_size = 0
        self.firmware_node_id = None
        self.firmware_read_offsets = {}
        self.file_read_handler_registered = False
        

    def connect(self, node_id=25):
        """Connect to the specific port with the given node ID"""
        self.node_id = node_id
        try:
            self.logger.log_connection_event(self.port, "Attempting connection", 
                                           f"Serial: {self.baudrate}, CAN: {self.can_bitrate}, Node ID: {self.node_id}")
            
            self.ser = serial.Serial(self.port, self.baudrate, timeout=0.2)
            self.logger.log_connection_event(self.port, "Serial port opened", f"Baudrate: {self.baudrate}")

            if not self.configure_can_adapter():
                self.logger.log_error("Failed to configure CAN adapter")
                self.ser.close() 
                self.ser = None
                return False

            self.logger.log_app_event(f"Closing manual serial port to hand control to dronecan for {self.port}...")
            self.ser.close()
            time.sleep(1.5)
            self.ser = None 

            # Create DroneCAN node
            self.node = dronecan.make_node(self.port, node_id=self.node_id, baudrate=self.baudrate)
            self.logger.log_app_event(f"DroneCAN node initialized on {self.port} with ID {self.node_id}")

            self.register_message_handlers()

            self.running = True
            self.rx_thread = threading.Thread(target=self._receive_loop, daemon=True)
            self.tx_thread = threading.Thread(target=self._transmit_loop, daemon=True)
            self.rx_thread.start()
            self.tx_thread.start()
            
            self.logger.log_connection_event(self.port, "Connected successfully")
            return True
        except serial.SerialException as e:
            self.logger.log_error(f"Serial port error on {self.port}: {e}")
            return False
        except Exception as e:
            self.logger.log_error(f"Connection error on {self.port}: {e}")
            return False

    def disconnect(self):
        """Disconnect this specific module"""
        self.running = False
        self.stop_periodic_broadcast()
        
        if self.rx_thread and self.rx_thread.is_alive():
            self.rx_thread.join(timeout=1.0)
        if self.tx_thread and self.tx_thread.is_alive():
            self.tx_thread.join(timeout=1.0)
        
        if self.node is not None:
            try:
                self.node.close()
            except Exception as e:
                self.logger.log_warning(f"Error closing DroneCAN node on {self.port}: {e}")
        self.node = None
        
        if self.ser and self.ser.is_open:
            self.ser.close()
            self.ser = None
            
        self.logger.log_connection_event(self.port, "Disconnected")

    def _receive_loop(self):
        while self.running:
            try:
                if self.node:
                    self.node.spin(0.05)
            except Exception as e:
                self.logger.log_error(f"Error in receive loop on {self.port}: {e}")
            time.sleep(0.01)

    def _transmit_loop(self):
        while self.running:
            if self.tx_queue:
                message, data_type = self.tx_queue.popleft()
                try:
                    if hasattr(message, '_type'):
                        self.node.broadcast(message)
                        self.logger.log_app_event(f"Broadcasted {data_type} message on {self.port} with node ID {self.node_id}.")
                except Exception as e: 
                    self.logger.log_error(f"Error broadcasting {data_type} message on {self.port}: {e}")
            time.sleep(0.01)

    def send_message(self, message, data_type):
        """Send message to broadcast queue"""
        self.tx_queue.append((message, data_type))

    def get_received_messages(self):
        """Get all received messages from the queue and clear it"""
        if not self.rx_queue:
            return []
        
        messages = list(self.rx_queue)
        self.rx_queue.clear()
        return messages

    def register_message_handlers(self):
        """Register handlers for incoming DroneCAN messages"""
        try:
            # Define message types to register
            message_types_to_register = [
                ('NodeStatus', 341),
                ('PowerCircuitStatus', 1091),
                ('GNSSFix2', 1061),
                ('GNSSFix', 1060),
                ('BatteryInfo', 1092),
                ('DeviceTemperature', 1110),
                ('CameraGimbalStatus', 1044),
                ('CameraGimbalGEOPOICommand', 1041),
                ('StaticTemperature', 1029),
                ('StaticPressure', 1028),
                ('RawAirData', 1027),
                ('Sideslip', 1026),
                ('AngleOfAttack', 1025),
                ('IndicatedAirspeed', 1021),
                ('TrueAirspeed', 1020),
                ('RawIMU', 1003),
                ('MagneticFieldStrength2', 1002),
                ('MagneticFieldStrength', 1001),
                ('AHRS_Solution', 1000),
                ('ActuatorStatus', 1011),
                ('Status', 1663) ,
                ('Panic' , 5)
            ]            
            registered_count = 0
            
            # Try to register using imports first
            try:
                from dronecan import uavcan
                for msg_name, msg_id in message_types_to_register:
                    try:
                        if msg_name == 'NodeStatus':
                            msg_type = uavcan.protocol.NodeStatus
                        elif msg_name == 'PowerCircuitStatus':
                            msg_type = uavcan.equipment.power.CircuitStatus
                        elif msg_name == 'GNSSFix2':
                            msg_type = uavcan.equipment.gnss.Fix2
                        elif msg_name == 'GNSSFix':
                            msg_type = uavcan.equipment.gnss.Fix
                        elif msg_name == 'BatteryInfo':
                            msg_type = uavcan.equipment.power.BatteryInfo
                        elif msg_name == 'DeviceTemperature':
                            msg_type = uavcan.equipment.device.Temperature
                        elif msg_name == 'CameraGimbalStatus':
                            msg_type = uavcan.equipment.camera_gimbal.Status
                        elif msg_name == 'CameraGimbalGEOPOICommand':
                            msg_type = uavcan.equipment.camera_gimbal.GEOPOICommand
                        elif msg_name == 'StaticTemperature':
                            msg_type = uavcan.equipment.air_data.StaticTemperature
                        elif msg_name == 'StaticPressure':
                            msg_type = uavcan.equipment.air_data.StaticPressure
                        elif msg_name == 'RawAirData':
                            msg_type = uavcan.equipment.air_data.RawAirData
                        elif msg_name == 'Sideslip':
                            msg_type = uavcan.equipment.air_data.Sideslip
                        elif msg_name == 'AngleOfAttack':
                            msg_type = uavcan.equipment.air_data.AngleOfAttack
                        elif msg_name == 'IndicatedAirspeed':
                            msg_type = uavcan.equipment.air_data.IndicatedAirspeed
                        elif msg_name == 'TrueAirspeed':
                            msg_type = uavcan.equipment.air_data.TrueAirspeed
                        elif msg_name == 'RawIMU':
                            msg_type = uavcan.equipment.ahrs.RawIMU
                        elif msg_name == 'MagneticFieldStrength2':
                            msg_type = uavcan.equipment.ahrs.MagneticFieldStrength2
                        elif msg_name == 'MagneticFieldStrength':
                            msg_type = uavcan.equipment.ahrs.MagneticFieldStrength
                        elif msg_name == 'AHRS_Solution':
                            msg_type = uavcan.equipment.ahrs.Solution
                        elif msg_name == 'ActuatorStatus':
                            msg_type = uavcan.equipment.actuator.Status
                        elif msg_name == 'Status':
                            msg_type = uavcan.equipment.beacon.Status
                        elif msg_name == 'Panic':
                            msg_type = uavcan.protocol.Panic
                        
                        
                        self.node.add_handler(msg_type, self._handle_incoming_message)
                        self.logger.log_app_event(f"{msg_name} handler registered on {self.port}")
                        registered_count += 1
                    except AttributeError:
                        self.logger.log_warning(f"Failed to import {msg_name} on {self.port}, will try by ID")
                        # Fall back to ID registration
                        self.node.add_handler(msg_id, self._handle_incoming_message)
                        self.logger.log_app_event(f"{msg_name} handler registered by ID on {self.port}")
                        registered_count += 1
                        
            except ImportError:
                # Fallback: register by ID only
                for msg_name, msg_id in message_types_to_register:
                    try:
                        self.node.add_handler(msg_id, self._handle_incoming_message)
                        self.logger.log_app_event(f"{msg_name} handler registered by ID on {self.port}")
                        registered_count += 1
                    except Exception as e:
                        self.logger.log_warning(f"Failed to register {msg_name} by ID on {self.port}: {e}")
            
            # Add generic catch-all as backup
            try:
                self.node.add_handler("*", self._handle_incoming_message)
                self.logger.log_app_event(f"Generic catch-all handler registered on {self.port}")
            except Exception as e:
                self.logger.log_warning(f"Failed to register generic handler on {self.port}: {e}")
            
            return registered_count > 0
            
        except Exception as e:
            self.logger.log_error(f"Error registering message handlers on {self.port}: {e}")
            return False    
    
    
    def register_param_callback(self, index, callback):
        """Register a callback for a specific parameter index"""
        self.param_callbacks[index] = callback

    def unregister_param_callback(self, index):
        """Unregister parameter callback"""
        if index in self.param_callbacks:
            del self.param_callbacks[index]


    def _handle_parameter_response(self, message, expected_index):
        try:
            if not isinstance(message, dict):
                return False
            data_type_id = message.get('data_type_id')
            decoded_data = message.get('decoded_data', {})
            source_node = message.get('source_node_id')
            
            # Only process GetSet responses (ID 11) from target node
            if data_type_id != 11 or source_node != self.current_node_id:
                return False
                
            # Extract parameter information
            param_name = decoded_data.get('name', '')
            if isinstance(param_name, (list, tuple)):
                # Convert byte array to string
                param_name = ''.join(chr(b) for b in param_name if b != 0)
            elif param_name is None:
                param_name = ''
                
            param_value = decoded_data.get('value', None)
            default_value = decoded_data.get('default_value', None)
            min_value = decoded_data.get('min_value', None)
            max_value = decoded_data.get('max_value', None)
            
            self.gui.log_message(f"Found valid parameter response: name='{param_name}', value={param_value}")
            
            # Extract values using real dronecan object attributes
            value_str, default_str, min_str, max_str, value_type = self._extract_parameter_values(
                param_value, default_value, min_value, max_value)
                
            # Only add if we have a valid parameter name
            if param_name and param_name.strip():
                # Add to treeview (in main thread)
                self.gui.root.after(0, self._add_parameter_to_tree, 
                                expected_index, param_name, value_str, default_str, min_str, max_str, value_type)
                self.gui.log_message(f"Successfully processed parameter: {param_name} = {value_str}")
                return True
            else:
                self.gui.log_message("Parameter name is empty, skipping")
                return False
                
        except Exception as e:
            self.gui.log_message(f"Error handling parameter response: {str(e)}")
            return False
    

    def send_firmware_update_request(self, node_id, image_file_path):
        """
        Sends a BeginFirmwareUpdate request to a node and handles the file transfer.
        """
        try:
            import os
            if not os.path.exists(image_file_path):
                self.logger.log_error(f"Firmware file not found at: {image_file_path}")
                return False

            # Read the firmware file in binary mode
            try:
                with open(image_file_path, 'rb') as f:
                    firmware_data = f.read()
            except Exception as e:
                self.logger.log_error(f"Error reading firmware file: {e}")
                return False
            
            file_size = len(firmware_data)
            self.logger.log_app_event(f"Firmware file loaded: {os.path.basename(image_file_path)}, size: {file_size} bytes")

            # Construct the BeginFirmwareUpdate request
            request = dronecan.uavcan.protocol.file.BeginFirmwareUpdate.Request()
            
            # FIX: Use node_id instead of id
            if hasattr(self, 'node_id'):
                request.source_node_id = self.node_id
            else:
                # Fallback: use a reasonable source node ID
                request.source_node_id = 100  # or self.node.node_id if that exists
                
            request.image_file_remote_path.path = os.path.basename(image_file_path).encode('utf-8')
            request.magic_number = 0  # Adjust if your node requires specific magic number

            # Track file transfer state
            self.firmware_data = firmware_data
            self.firmware_size = file_size
            self.firmware_node_id = node_id
            self.firmware_transfer_active = True
            self.firmware_read_offsets = {}  # Track read offsets per node

            def on_response(event):
                if event is None:
                    self.logger.log_app_event(f"Firmware update request to node {node_id} timed out.")
                    self.firmware_transfer_active = False
                    return

                response = event.response
                if response.error == response.ERROR_OK:
                    self.logger.log_app_event(f"Node {node_id} accepted firmware update request.")
                    self.logger.log_app_event("File transfer server is ready. Node will now request file data.")
                    
                    # The node should now start sending Read requests
                    # We'll handle those in the file read handler below
                    
                else:
                    error_map = {
                        response.ERROR_UNKNOWN_ERROR: "UNKNOWN_ERROR",
                        response.ERROR_INVALID_IMAGE: "INVALID_IMAGE", 
                        response.ERROR_INVALID_MODE: "INVALID_MODE",
                        response.ERROR_INVALID_SIZE: "INVALID_SIZE",
                        response.ERROR_TEMPORARILY_UNAVAILABLE: "TEMPORARILY_UNAVAILABLE",
                    }
                    error_str = error_map.get(response.error, f"UNKNOWN_ERROR ({response.error})")
                    self.logger.log_app_event(f"Node {node_id} rejected update: {error_str}")
                    self.firmware_transfer_active = False

            # Register file read handler if not already done
            if not hasattr(self, 'file_read_handler_registered'):
                try:
                    self.node.add_handler(dronecan.uavcan.protocol.file.Read, self._handle_file_read_request)
                    self.file_read_handler_registered = True
                    self.logger.log_app_event("File read handler registered")
                except Exception as e:
                    self.logger.log_error(f"Failed to register file read handler: {e}")
                    return False

            # Send the request
            self.node.request(request, node_id, on_response, timeout=10.0)
            self.logger.log_app_event(f"Sent BeginFirmwareUpdate to node {node_id}")
            return True

        except Exception as e:
            self.logger.log_error(f"Error sending firmware update request: {e}")
            import traceback
            self.logger.log_error(f"Traceback: {traceback.format_exc()}")
            self.firmware_transfer_active = False
            return False
    def _handle_file_read_request(self, event):
        """
        Handle file read requests from nodes during firmware update.
        """
        if not self.firmware_transfer_active:
            return

        try:
            request = event.request
            source_node = event.transfer.source_node_id
            
            # Only handle requests from our target node
            if source_node != self.firmware_node_id:
                self.logger.log_app_event(f"Ignoring file read from non-target node {source_node}")
                return

            # Initialize or get the read offset for this node
            if source_node not in self.firmware_read_offsets:
                self.firmware_read_offsets[source_node] = 0

            offset = self.firmware_read_offsets[source_node]
            
            # Check if the requested offset matches our current position
            if request.offset != offset:
                self.logger.log_app_event(f"Node {source_node} requested offset {request.offset}, expected {offset}")
                # Still try to serve the requested offset
                offset = request.offset

            # Calculate how much data to send (max 256 bytes per transfer)
            remaining_data = self.firmware_size - offset
            chunk_size = min(256, remaining_data)
            
            # Create response
            response = dronecan.uavcan.protocol.file.Read.Response()
            
            if offset >= self.firmware_size:
                # End of file
                response.error.value = response.error.OK
                response.data = b''
                self.logger.log_app_event(f"Firmware transfer complete for node {source_node}")
                self.firmware_transfer_active = False
            else:
                # Send data chunk
                response.error.value = response.error.OK
                response.data = self.firmware_data[offset:offset + chunk_size]
                
                # Update offset for next request
                self.firmware_read_offsets[source_node] = offset + chunk_size
                
                # Log progress
                progress = (offset + chunk_size) / self.firmware_size * 100
                self.logger.log_app_event(f"Sent firmware chunk to node {source_node}: {chunk_size} bytes, progress: {progress:.1f}%")

            # Send the response
            self.node.respond(response, source_node, event.transfer.transfer_id)
            
        except Exception as e:
            self.logger.log_error(f"Error handling file read request: {e}")
            import traceback
            self.logger.log_error(f"Traceback: {traceback.format_exc()}")
            # Send error response
            response = dronecan.uavcan.protocol.file.Read.Response()
            response.error.value = response.error.INVALID_VALUE
            try:
                self.node.respond(response, event.transfer.source_node_id, event.transfer.transfer_id)
            except:
                pass   
    
    def get_queued_param_response(self, index, timeout=3.0):
        start_time = time.time()
        while time.time() - start_time < timeout:
            # Check the queue for a response
            if self.param_response_queue:
                # Use a list to temporarily hold items if they don't match
                temp_queue = []    
                # Iterate through the queue to find the desired index
                while self.param_response_queue:
                    response = self.param_response_queue.popleft()
                    if response['index'] == index:
                        for item in temp_queue:
                            self.param_response_queue.appendleft(item) 
                        return response
                    else:
                        temp_queue.append(response)
                # Re-queue all items if no match was found in this cycle
                for item in temp_queue:
                    self.param_response_queue.append(item)
                
            time.sleep(0.01) # Short sleep to yield and prevent CPU hogging
        return None

    def add_message_callback(self, callback):
        self.message_callbacks.append(callback)
    
    def remove_message_callback(self, callback):
        if callback in self.message_callbacks:
            self.message_callbacks.remove(callback)
    
    def _handle_incoming_message(self, event):
        try:
            # Handle both event types (message received events and transfer objects)
            if hasattr(event, 'transfer'):
                transfer = event.transfer
                message_obj = event.message if hasattr(event, 'message') else None
            else:
                transfer = event
                message_obj = None

            # Let the message handler process and decode the message
            decoded_data = self.message_handler.handle_received_message(transfer, message_obj)
           
            # Store both the raw metadata AND the decoded data
            self.rx_queue.append({
                'timestamp': time.time(),
                'source_node_id': transfer.source_node_id,
                'data_type_id': transfer.data_type_id,
                'transfer': transfer,
                'message': message_obj,
                'decoded_data': decoded_data  # Add the decoded data here!
            })
            
            for callback in self.message_callbacks:
                try:
                    callback(event)
                except Exception as e:
                    self.logger.log_error(f"Error in message callback on {self.port}: {e}")
                    
        except Exception as e:
            self.logger.log_error(f"Error handling incoming message on {self.port}: {e}")

    def configure_can_adapter(self):
        '''Configure the USB-CAN-A adapter with the specified CAN bit rate'''
        self.logger.log_app_event(f"Configuring CAN adapter on {self.port}...")
        
        if not self.ser or not self.ser.is_open:
            self.logger.log_error(f"Serial port {self.port} not open. Cannot configure CAN adapter.")
            return False

        try:
            # Test communication
            self.ser.flushInput()
            self.ser.flushOutput()
            
            version_command = b'V\r\n'
            self.ser.write(version_command)
            time.sleep(0.5)
            
            response = self.ser.read(self.ser.in_waiting or 100)
            if response:
                version_info = response.decode('ascii', errors='ignore').strip()
                self.logger.log_app_event(f"Adapter version response on {self.port}: {version_info}")
            else:
                self.logger.log_warning(f"No response to version command on {self.port}")
                
            # Reset adapter
            self.ser.write(b'\r\n\r\n')
            time.sleep(0.2)
            self.ser.flushInput()
            
            # Close any existing connection
            self.ser.write(b'C\r\n')
            time.sleep(0.2)
            response = self.ser.read(100).decode('ascii', errors='ignore').strip()
            self.logger.log_app_event(f"Close response on {self.port}: {response}")
            
            # Set CAN bit rate
            bitrate_commands = {
                1000000: b'S8\r\n',
                500000:  b'S6\r\n',  # Added 500 kbps
                250000:  b'S5\r\n',  # Added 250 kbps
                125000:  b'S4\r\n'   # Added 125 kbps
            }
            
            if self.can_bitrate in bitrate_commands:
                command = bitrate_commands[self.can_bitrate]
                self.ser.flushInput()
                self.ser.write(command)
                time.sleep(0.3)
                
                response = self.ser.read(100).decode('ascii', errors='ignore').strip()
                self.logger.log_app_event(f"Bitrate command response on {self.port}: {response}")
                
                if response.upper() in ['OK', '\r', '\n', '\r\n'] or not response:
                    self.logger.log_app_event(f"CAN bit rate command accepted on {self.port}: {self.can_bitrate}")
                else:
                    self.logger.log_warning(f"Unexpected response to bitrate command on {self.port}: {response}")
            else:
                self.logger.log_warning(f"Unsupported CAN bit rate on {self.port}: {self.can_bitrate}")
                return False
            
            # Open CAN channel
            open_commands = [b'O\r\n', b'O\r', b'O\n', b'O']
            
            for open_cmd in open_commands:
                self.ser.flushInput()
                self.ser.write(open_cmd)
                time.sleep(0.2)
                
                response = self.ser.read(100).decode('ascii', errors='ignore').strip()
                self.logger.log_app_event(f"Open command '{open_cmd}' response on {self.port}: {response}")
                
                if response.upper() in ['OK', '\r', '\n', '\r\n'] or not response:
                    self.logger.log_app_event(f"CAN channel opened successfully on {self.port}")
                    return True
            
            # Final attempt
            self.ser.write(b'\r\n')
            time.sleep(0.1)
            self.ser.write(b'C\r\n')
            time.sleep(0.1)
            self.ser.write(b'O\r\n')
            time.sleep(0.2)
            
            response = self.ser.read(100).decode('ascii', errors='ignore').strip()
            self.logger.log_app_event(f"Final open response on {self.port}: {response}")
            
            if "ERROR" not in response.upper():
                self.logger.log_app_event(f"CAN channel assumed open on {self.port}")
                return True
            else:
                self.logger.log_error(f"Failed to open CAN channel on {self.port}: {response}")
                return False
                
        except Exception as e:
            self.logger.log_error(f"Error configuring CAN adapter on {self.port}: {e}")
            return False

    def send_get_node_info_request(self, node_id):
        """Send GetNodeInfo service request to a specific node"""
        try:
            request = dronecan.uavcan.protocol.GetNodeInfo.Request()
            
            def on_response(event):
                if event is None:
                    self.logger.log_app_event(f"GetNodeInfo request to node {node_id} timed out")
                    return
                
                try:
                    response = event.response
                    self.logger.log_app_event(f"Received GetNodeInfo from node {node_id}: {response.name}")
                    
                    decoded_data = {
                        'name': str(response.name),
                        'software_version': f"{response.software_version.major}.{response.software_version.minor}.{response.software_version.vcs_commit}",
                        'hardware_version': f"{response.hardware_version.major}.{response.hardware_version.minor}",
                        'hardware_uid': list(response.hardware_version.unique_id)
                    }
                    self.rx_queue.append({
                        'timestamp': time.time(),
                        'source_node_id': node_id,
                        'data_type_id': 1,
                        'transfer': event.transfer,
                        'message': response,
                        'decoded_data': decoded_data
                    })
                except Exception as ex:
                    self.logger.log_app_event(f"GetNodeInfo request to node {node_id} failed: {str(ex)}")
            
            # Use the correct request method for service calls
            self.node.request(request, node_id, on_response, timeout=1.0)
            self.logger.log_app_event(f"Sent GetNodeInfo request to node {node_id}")
            return True
            
        except Exception as e:
            self.logger.log_app_event(f"Error sending GetNodeInfo request: {str(e)}")
            return False

    def send_Restart_node_request(self, node_id):
        request, target_id = self.message_handler.create_restart_node_request(node_id)
        if request:
            # Define a callback to handle the response
            def on_response(event):
                if event is None:
                    self.logger.log_error(f"RestartNode request to node {node_id} timed out")
                else:
                    # event is the response object
                    response = event.response
                    self.logger.log_info(f"Received RestartNode ACK from node {node_id}")
                    
                    # You can check specific response fields if they exist
                    # For RestartNode, the response is typically empty, but you can log it
                    self.logger.log_debug(f"Response: {response}")
                    
                    # Additional checks based on the response structure
                    if hasattr(response, 'ok') and response.ok:
                        self.logger.log_info(f"Node {node_id} acknowledged restart successfully")
                    else:
                        self.logger.log_info(f"Node {node_id} responded but with non-OK status")

            # Send as a SERVICE REQUEST with timeout
            self.node.request(request, target_id, on_response, timeout=5.0)  # 5 second timeout
            return True
        return False

    def send_parameter_get_request(self, target_node_id, index):
        """Send parameter get request for specific index"""
        try:
            request = dronecan.uavcan.protocol.param.GetSet.Request()
            request.index = index  # name left empty for index-based get
            def on_response(event):
                if event is None:
                    # self.logger.log_app_event(f"GetSet request to node {target_node_id} (index={index}) timed out")
                    return
                # Extract response data
                response = event.response
                try:
                    # Decode the parameter name (may be byte array)
                    if hasattr(response.name, '__iter__') and not isinstance(response.name, str):
                        name_bytes = [b for b in response.name if b != 0]
                        param_name = bytes(name_bytes).decode('utf-8', errors='replace')
                    else:
                        param_name = str(response.name)
                    # Extract value, default, min, max
                    value_obj = response.value
                    default_obj = response.default_value
                    min_obj = response.min_value
                    max_obj = response.max_value
                    # Create decoded data structure
                    decoded_data = {
                        'name': param_name,
                        'value': value_obj,
                        'default_value': default_obj,
                        'min_value': min_obj,
                        'max_value': max_obj,
                        'type': self._get_param_type(value_obj)
                    }
                    # Add to rx_queue so GUI can pick it up
                    self.rx_queue.append({
                        'timestamp': time.time(),
                        'source_node_id': target_node_id,
                        'data_type_id': 11,  # GetSet
                        'transfer': event.transfer,
                        'message': response,
                        'decoded_data': decoded_data
                    })

                    # self.logger.log_app_event(f"Received GetSet response from node {target_node_id}: {param_name}")

                except Exception as e:
                    self.logger.log_error(f"Error decoding GetSet response: {e}")
            # Send the service request
            self.node.request(request, target_node_id, on_response, timeout=0.1)
            self.logger.log_app_event(f"Sent GetSet (get by index={index}) to node {target_node_id}")
            return True

        except Exception as e:
            self.logger.log_app_event(f"Error sending parameter get request: {str(e)}")
            return False
    def _get_param_type(self, value_obj):
        """Determine parameter type from UAVCAN Value union"""
        if value_obj is None:
            return "unknown"
        if hasattr(value_obj, 'integer_value'):
            return "int"
        elif hasattr(value_obj, 'real_value'):
            return "float"
        elif hasattr(value_obj, 'boolean_value'):
            return "bool"
        elif hasattr(value_obj, 'string_value'):
            return "string"
        else:
            return "unknown"

    def send_parameter_erase_request(self, node_id):
       
        if not self.node:
            self.logger.log_app_event("Cannot send erase request: not connected", logging.ERROR)
            return False
        try:
            request = dronecan.uavcan.protocol.param.ExecuteOpcode.Request(opcode=1)
            def on_response(event):
                if event is None:
                    self.logger.log_app_event(f"Timeout on ExecuteOpcode(ERASE) response from node {node_id}", logging.WARNING)
                else:
                    self.logger.log_app_event(f"ExecuteOpcode(ERASE) response from node {node_id}: {event.response}", logging.INFO)
            self.node.request(request, node_id, on_response)
            self.logger.log_app_event(f"Sent ExecuteOpcode(ERASE) to node {node_id}", logging.INFO)
            return True
        except Exception as e:
            self.logger.log_app_event(f"Failed to send parameter erase request to node {node_id}: {e}", logging.ERROR)
            return False

    def send_parameter_set_request(self, target_node_id, name, value, value_type):
        """Send parameter set request with proper response handling"""
        try:
            request = dronecan.uavcan.protocol.param.GetSet.Request()
            request.name = name
            # Build value based on type
            if value_type == "int":
                request.value.integer_value = int(value)
            elif value_type == "float":
                request.value.real_value = float(value)
            elif value_type == "bool":
                request.value.boolean_value = str(value).lower() in ('true', '1', 'on', 'yes')
            elif value_type == "string":
                request.value.string_value = str(value)
            else:
                raise ValueError(f"Unsupported value type: {value_type}")

            def on_response(event):
                if event is None:
                    self.logger.log_app_event(f"Parameter set request to node {target_node_id} (name={name}) timed out")
                    return
                # Handle the response directly - don't use message_handler for service responses
                try:
                    response = event.response
                    # Extract parameter information from response
                    param_name = response.name
                    if isinstance(param_name, (list, tuple)):
                        # Convert byte array to string
                        param_name = ''.join(chr(b) for b in param_name if b != 0)
                    elif param_name is None:
                        param_name = ''
                    # Extract values from response using our helper method
                    value_str, default_str, min_str, max_str, resp_value_type = self._extract_parameter_values(
                        response.value, response.default_value, response.min_value, response.max_value
                    )
                    # Create decoded data structure for GUI
                    decoded_data = {
                        'name': param_name,
                        'value': value_str,
                        'default_value': default_str,
                        'min_value': min_str,
                        'max_value': max_str,
                        'type': resp_value_type,
                        'response_type': 'set'  # ← Critical flag for GUI
                    }    
                    # Add to rx_queue for GUI display
                    self.rx_queue.append({
                        'timestamp': time.time(),
                        'source_node_id': target_node_id,
                        'data_type_id': 11,  # GetSet ID
                        'transfer': event.transfer,
                        'message': response,
                        'decoded_data': decoded_data
                    }) 
                    self.logger.log_app_event(f"Parameter {param_name} set successfully to {value_str}")    
                except Exception as e:
                    self.logger.log_error(f"Error processing parameter set response: {e}")
                    # Still add a basic message to the queue
                    self.rx_queue.append({
                        'timestamp': time.time(),
                        'source_node_id': target_node_id,
                        'data_type_id': 11,
                        'transfer': event.transfer,
                        'message': event.response,
                        'decoded_data': {'error': str(e), 'response_type': 'set'}
                    })

            # Send the request
            self.node.request(request, target_node_id, on_response, timeout=2.0)
            self.logger.log_app_event(f"Sent GetSet (set {name}={value}) to node {target_node_id}")
            return True
        except Exception as e:
            self.logger.log_app_event(f"Error sending parameter set request: {str(e)}")
            return False

    def _extract_parameter_values(self, value_obj, default_obj, min_obj, max_obj):
        """Extract parameter values from real dronecan parameter objects"""
        def get_value(obj):
            if obj is None:
                return "N/A", "unknown"
            try:
                # Check which field is active using hasattr
                if hasattr(obj, 'integer_value'):
                    return str(obj.integer_value), "int"
                elif hasattr(obj, 'real_value'):
                    return f"{obj.real_value:.6f}", "float"
                elif hasattr(obj, 'boolean_value'):
                    return "True" if obj.boolean_value else "False", "bool"
                elif hasattr(obj, 'string_value'):
                    # string_value is a plain string in real dronecan objects
                    return str(obj.string_value), "string"
                else:
                    return "N/A", "unknown"
            except Exception:
                return "N/A", "unknown"

        value_str, value_type = get_value(value_obj)
        default_str, _ = get_value(default_obj)
        min_str, _ = get_value(min_obj)
        max_str, _ = get_value(max_obj)
        return value_str, default_str, min_str, max_str, value_type

    def send_node_status_broadcast(self, uptime_sec, health=0, mode=3, vendor_status=0):
        """Send a NodeStatus broadcast message"""
        status_msg = self.message_handler.create_node_status_broadcast(uptime_sec, health, mode, vendor_status)     
        try:
          self.node.broadcast(status_msg)
          self.logger.log_app_event(f"NodeStatus message broadcasted successfully on {self.port} with node ID {self.node_id}.")
          return True
        except Exception as e:
          self.logger.log_error(f"Failed to broadcast NodeStatus message on {self.port}: {e}")
          return False

    # Message broadcasting methods for different packet types
    def broadcast_power_circuit_status(self, circuit_id, voltage, current, error_flags=0):
        """Broadcast PowerCircuitStatus message"""
        msg = self.message_handler.create_circuit_status(circuit_id, voltage, current, error_flags)
        if msg:
            self.send_message(msg, 'PowerCircuitStatus')
            return True
        return False

    def broadcast_gnss_fix(self, latitude, longitude, altitude, sats_used, status=3):
        """Broadcast GNSSFix message"""
        msg = self.message_handler.create_gnss_fix(latitude, longitude, altitude, sats_used, status)
        if msg:
            self.send_message(msg, 'GNSSFix')
            return True
        return False

    def broadcast_gnss_fix2(self, latitude, longitude, altitude, sats_used, status=3):
        """Broadcast GNSSFix2 message"""
        msg = self.message_handler.create_gnss_fix2(latitude, longitude, altitude, sats_used, status)
        if msg:
            self.send_message(msg, 'GNSSFix2')
            return True
        return False

    def broadcast_battery_info(self, voltage, current, temperature, state_of_charge_pct):
        """Broadcast BatteryInfo message"""
        msg = self.message_handler.create_battery_info(voltage, current, temperature, state_of_charge_pct)
        if msg:
            self.send_message(msg, 'BatteryInfo')
            return True
        return False

    def broadcast_device_temperature(self,temperature):
        """Broadcast DeviceTemperature message"""
        msg = self.message_handler.create_device_temperature(temperature)
        if msg:
            self.send_message(msg, 'DeviceTemperature')
            return True
        return False

    def broadcast_camera_gimbal_status(self, gimbal_id , mode):
        """Broadcast CameraGimbalStatus message"""
        msg = self.message_handler.create_camera_gimbal_status(gimbal_id, mode)
        if msg:
            self.send_message(msg, 'CameraGimbalStatus')
            return True
        return False

    def broadcast_static_temperature(self, static_temperature):
        """Broadcast StaticTemperature message"""
        msg = self.message_handler.create_static_temperature(static_temperature)
        if msg:
            self.send_message(msg, 'StaticTemperature')
            return True
        return False

    def broadcast_static_pressure(self, static_pressure):
        """Broadcast StaticPressure message"""
        msg = self.message_handler.create_static_pressure(static_pressure)
        if msg:
            self.send_message(msg, 'StaticPressure')
            return True
        return False

    def broadcast_raw_air_data(self, static_pressure, differential_pressure, static_temperature , differential_pressure_sensor_temperature, static_air_temperature, pitot_temperature):
        """Broadcast RawAirData message"""
       
        msg = self.message_handler.create_raw_air_data(static_pressure, differential_pressure, static_temperature ,differential_pressure_sensor_temperature, static_air_temperature, pitot_temperature)
        if msg:
            self.send_message(msg,'RawAirData')
            return True
        return False

    def broadcast_sideslip(self, sideslip_angle):
        """Broadcast Sideslip message"""
        msg = self.message_handler.create_sideslip(sideslip_angle)
        if msg:
            self.send_message(msg, 'Sideslip')
            return True
        return False

    def broadcast_angle_of_attack(self, angle_of_attack):
        """Broadcast AngleOfAttack message"""
        msg = self.message_handler.create_angle_of_attack(angle_of_attack)
        if msg:
            self.send_message(msg,'AngleOfAttack')
            return True
        return False

    def broadcast_indicated_airspeed(self, indicated_airspeed):
        """Broadcast IndicatedAirspeed message"""
        msg = self.message_handler.create_indicated_airspeed(indicated_airspeed)
        if msg:
            self.send_message(msg, 'IndicatedAirspeed')
            return True
        return False

    def broadcast_true_airspeed(self, true_airspeed):
        """Broadcast TrueAirspeed message"""
        msg = self.message_handler.create_true_airspeed(true_airspeed)
        if msg:
            self.send_message(msg, 'TrueAirspeed')
            return True
        return False

    def broadcast_raw_imu(self, accelerometer, gyroscope):
        """Broadcast RawIMU message"""
        msg = self.message_handler.create_raw_imu(accelerometer, gyroscope)
        if msg:
            self.send_message(msg, 'RawIMU')
            return True
        return False
    def broadcast_panic(self, reason_text):
        """Broadcast RawIMU message"""
        msg = self.message_handler.create_panic_message(reason_text)
        if msg:
            self.send_message(msg, 'Panic')
            return True
        return False


    def broadcast_magnetic_field_strength(self, magnetic_field):
        """Broadcast MagneticFieldStrength message"""
        msg = self.message_handler.create_magnetic_field_strength(magnetic_field)
        if msg:
            self.send_message(msg, 'MagneticFieldStrength')
            return True
        return False

    def broadcast_magnetic_field_strength2(self, magnetic_field):
        """Broadcast MagneticFieldStrength2 message"""
        msg = self.message_handler.create_magnetic_field_strength2(magnetic_field)
        if msg:
            self.send_message(msg, 'MagneticFieldStrength2')
            return True
        return False

    def broadcast_ahrs_solution(self, orientation):
        """Broadcast AHRS_Solution message"""
        msg = self.message_handler.create_ahrs_solution(orientation)
        if msg:
            self.send_message(msg, 'AHRS_Solution')
            return True
        return False

    def broadcast_actuator_status(self, actuator_id, position, force, speed):
        """Broadcast ActuatorStatus message"""
        msg = self.message_handler.create_actuator_status(actuator_id, position, force, speed)
        if msg:
            self.send_message(msg, 'ActuatorStatus')
            return True
        return False
    def query_equipment_status(self, node_id=None):
        """Query equipment status from specific node"""
        if node_id is None:
            node_id = self.node_id
            
        # Send GetNodeInfo to get basic status
        return self.send_get_node_info_request(node_id)
        
    def request_beacon_status(self):
        """Request beacon status broadcast"""
        # This would trigger the ESP32 to send a beacon status message
        # You might need to implement a custom service call for this
        pass
        
    def request_power_status(self):
        """Request power circuit status broadcast"""
        # This would trigger the ESP32 to send power circuit status messages
        pass

    def broadcast_status(self, status_text, uptime_sec, health=0, mode=3):
        """Broadcast Status message"""
        msg = self.message_handler.create_status(status_text, uptime_sec, health, mode)
        if msg:
            self.send_message(msg, 'Status')
            return True
        return False

    # Periodic broadcasting methods
    def start_periodic_broadcast(self, packet_type, interval=1.0, **kwargs):
        """Start periodic broadcasting of a specific packet type"""
        self.periodic_broadcast_enabled = True
        self.periodic_broadcast_interval = interval
        self.periodic_broadcast_type = packet_type
        self.periodic_broadcast_params = kwargs
        
        if not self.periodic_broadcast_running:
            self.periodic_broadcast_running = True
            self.periodic_broadcast_thread = threading.Thread(
                target=self._periodic_broadcast_worker, 
                daemon=True
            )
            self.periodic_broadcast_thread.start()
            self.logger.log_app_event(f"Started periodic {packet_type} broadcasting on {self.port} every {interval}s")

    def stop_periodic_broadcast(self):
        """Stop periodic broadcasting"""
        self.periodic_broadcast_enabled = False
        self.periodic_broadcast_running = False
        self.logger.log_app_event(f"Stopped periodic broadcasting on {self.port}")

    def _periodic_broadcast_worker(self):
        """Worker function for periodic broadcasting"""
        while self.periodic_broadcast_running and self.running:
            if self.periodic_broadcast_enabled:
                try:
                    self._broadcast_single_packet(
                        self.periodic_broadcast_type, 
                        **self.periodic_broadcast_params
                    )
                except Exception as e:
                    self.logger.log_error(f"Error in periodic broadcast on {self.port}: {e}")
            
            time.sleep(self.periodic_broadcast_interval)

    def _broadcast_single_packet(self, packet_type, **kwargs):
        """Broadcast a single packet based on type and parameters"""
        if packet_type == "Node Status (Broadcast)":
            self.send_node_status_broadcast(
                kwargs.get('uptime_sec', 0),
                kwargs.get('health', 0),
                kwargs.get('mode', 3)
            )
        elif packet_type == "Power Circuit Status":
            self.broadcast_power_circuit_status(
                kwargs.get('circuit_id', 0),
                kwargs.get('voltage', 12.0),
                kwargs.get('current', 1.5)
            )
        elif packet_type == "GNSS Fix":
            self.broadcast_gnss_fix(
                kwargs.get('latitude', 37.7749),
                kwargs.get('longitude', -122.4194),
                kwargs.get('altitude', 10.0),
                kwargs.get('sats_used', 8)
            )
        elif packet_type == "GNSS Fix2":
            self.broadcast_gnss_fix2(
                kwargs.get('latitude', 37.7749),
                kwargs.get('longitude', -122.4194),
                kwargs.get('altitude', 10.0),
                kwargs.get('sats_used', 8)
            )
        elif packet_type == "Battery Info":
            self.broadcast_battery_info(
                kwargs.get('voltage', 12.6),
                kwargs.get('current', 2.1),
                kwargs.get('temperature', 300),
                kwargs.get('state_of_charge', 85)
            )
        elif packet_type == "Device Temperature":
             self.broadcast_device_temperature(
                kwargs.get('temperature', 300)
             )
        elif packet_type =="Camera Gimbal Status":
            self.broadcast_camera_gimbal_status( 
                int(kwargs.get('gimbal_id' , 1)),
                int(kwargs.get('mode' , 0))
                 )
        elif packet_type =='Static Temperature':
            self.broadcast_static_temperature( 
                kwargs.get('temperature' , 300)
            )
        elif packet_type =="Static Pressure":
            self.broadcast_static_pressure( 
                kwargs.get('pressure' , 101325)
            )
        elif packet_type =="RawAirData":
             self.broadcast_raw_air_data(
                kwargs.get('static_pressure', 11000) , 
                kwargs.get('diff_pressure', 300) , 
                kwargs.get('static_temp' , 300) , 
                kwargs.get('differential_pressure_sensor_temp' , 300)  , 
                kwargs.get('static_air_temp' ,300) , 
                kwargs.get('pitot_temp' , 300)
                )
        elif packet_type =="Sideslip":
            self.broadcast_sideslip (  
                kwargs.get('sideslip_angle' , 10)
                )
        elif packet_type =="Angle of Attack":
            self.broadcast_angle_of_attack ( 
                kwargs.get('aoa_angle' , 10)
                )
        elif packet_type =="Indicated Airspeed":
            self.broadcast_indicated_airspeed (
                 kwargs.get('ias' , 10)
                )
        elif packet_type =="True Airspeed":
            self.broadcast_true_airspeed (
                kwargs.get('tas', 10)
                )
        elif packet_type == "Raw IMU":
            accel = [  kwargs.get('accel_x',100) ,  kwargs.get('accel_y',100) ,  kwargs.get('accel_z' , 100)]
            gyro  = [  kwargs.get('gyro_x' , 100) , kwargs.get('gyro_y' , 100)   ,  kwargs.get('gyro_z' , 100)]
            self.broadcast_raw_imu(accel, gyro)
        elif packet_type == "Magnetic Field Strength":
            mag_field=[ kwargs.get('mag_x', 10) ,   kwargs.get('mag_y' ,10)  , kwargs.get('mag_z' , 10)]
            self.broadcast_magnetic_field_strength(mag_field)
        elif packet_type == "Magnetic Field Strength 2":
            mag_field2=[ kwargs.get('mag2_x', 10) ,  kwargs.get('mag2_y',10)  , kwargs.get('mag2_z' , 10)]
            self.broadcast_magnetic_field_strength2(mag_field2)
        elif packet_type == "AHRS Solution":
            orientation = [kwargs.get('quat_x' , 10) , kwargs.get('quat_y', 10) ,  kwargs.get('quat_z' ,10) , kwargs.get('quat_w' , 0)  ]
            self.broadcast_ahrs_solution(orientation)
        elif packet_type == "Actuator Status":
            self.broadcast_actuator_status( 
                                        kwargs.get('actuator_id',1) ,  
                                        kwargs.get('actuator_pos',10) , 
                                        kwargs.get('actuator_force' ,10) , 
                                        kwargs.get('actuator_speed' ,10)
                                         )
        elif packet_type == "Panic":
                     self.broadcast_panic ( 
                                        kwargs.get('reason_text', " ")
                                          )
