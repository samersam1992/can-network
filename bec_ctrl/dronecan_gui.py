import sys
import os
from multiprocessing import freeze_support

# Force dronecan to use threaded I/O (critical for PyInstaller)
os.environ['UAVCAN__IO__PREFER_THREAD'] = '1'
# PyInstaller DSDL fix
if getattr(sys, 'frozen', False):
    dsdl_path = os.path.join(sys._MEIPASS, 'dronecan', 'dsdl_specs')
    os.environ['UAVCAN_DSDL_PATH'] = dsdl_path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import time
import serial.tools.list_ports
from dronecan_comm_module import DroneCANCommModule
from dronecan_logger import DroneCANLogger
import logging
from status_monitor import StatusMonitor, StatusMonitorGUI
from datetime import datetime
import json

import sys
import os

# PyInstaller runtime patch for dronecan
if getattr(sys, 'frozen', False):
    # Running as compiled executable
    base_path = sys._MEIPASS
else:
    # Running as script
    base_path = os.path.dirname(os.path.abspath(__file__))

# Fix for dronecan protocol detection
import dronecan
from dronecan import driver, node, uavcan

# Monkey patch to fix protocol detection in frozen environment
original_getattr = dronecan.UAVCANException.__getattribute__

def patched_getattr(self, name):
    try:
        return original_getattr(self, name)
    except AttributeError:
        if name == 'protocol':
            return None
        raise

dronecan.UAVCANException.__getattribute__ = patched_getattr





class NodePropertiesFrame(ttk.Frame):
    def __init__(self, parent, gui):
        super().__init__(parent)
        self.gui = gui
        self.current_node_id = None
        self.node_parameters = {}
        self.param_index = 0
        self.is_fetching_params = False
        self.is_storing_params = False
        self.setup_ui()
        
    def setup_ui(self):
        # Main frame
        main_frame = ttk.LabelFrame(self, text="Node Properties", padding="10")
        main_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Node info section
        info_frame = ttk.LabelFrame(main_frame, text="Node Information", padding="10")
        info_frame.pack(fill="x", pady=(0, 10))
        
        # Create a grid layout for better alignment
        info_grid = ttk.Frame(info_frame)
        info_grid.pack(fill="x", padx=5, pady=5)
        
        # Row 0: Node ID and Name
        ttk.Label(info_grid, text="Node ID:", font=('Arial', 9, 'bold')).grid(row=0, column=0, sticky="w", pady=2)
        self.node_id_var = tk.StringVar(value="[Not Selected]")
        ttk.Label(info_grid, textvariable=self.node_id_var, font=('Arial', 9), width=8).grid(row=0, column=1, sticky="w", pady=2)
        
        ttk.Label(info_grid, text="Name:", font=('Arial', 9, 'bold')).grid(row=0, column=2, sticky="w", pady=2, padx=(20,0))
        self.node_name_var = tk.StringVar(value="")
        ttk.Label(info_grid, textvariable=self.node_name_var, font=('Arial', 9)).grid(row=0, column=3, sticky="w", pady=2)
        
        # Row 1: Mode, Health, Uptime
        ttk.Label(info_grid, text="Mode:", font=('Arial', 9, 'bold')).grid(row=1, column=0, sticky="w", pady=2)
        self.mode_var = tk.StringVar(value="UNKNOWN")
        mode_label = ttk.Label(info_grid, textvariable=self.mode_var, font=('Arial', 9), width=15)
        mode_label.grid(row=1, column=1, sticky="w", pady=2)
        
        ttk.Label(info_grid, text="Health:", font=('Arial', 9, 'bold')).grid(row=1, column=2, sticky="w", pady=2, padx=(20,0))
        self.health_var = tk.StringVar(value="UNKNOWN")
        health_label = ttk.Label(info_grid, textvariable=self.health_var, font=('Arial', 9), width=12)
        health_label.grid(row=1, column=3, sticky="w", pady=2)
        
        ttk.Label(info_grid, text="Uptime:", font=('Arial', 9, 'bold')).grid(row=1, column=4, sticky="w", pady=2, padx=(20,0))
        self.uptime_var = tk.StringVar(value="0:00:00")
        ttk.Label(info_grid, textvariable=self.uptime_var, font=('Arial', 9), width=8).grid(row=1, column=5, sticky="w", pady=2)
        
        # Row 2: Vendor-specific code
        ttk.Label(info_grid, text="Vendor Code:", font=('Arial', 9, 'bold')).grid(row=2, column=0, sticky="w", pady=2)
        self.vendor_code_var = tk.StringVar(value="")
        ttk.Label(info_grid, textvariable=self.vendor_code_var, font=('Arial', 9), width=8).grid(row=2, column=1, sticky="w", pady=2)
        
        # Row 3: Software version
        ttk.Label(info_grid, text="Software:", font=('Arial', 9, 'bold')).grid(row=3, column=0, sticky="w", pady=2)
        self.sw_version_var = tk.StringVar(value="")
        ttk.Label(info_grid, textvariable=self.sw_version_var, font=('Arial', 9)).grid(row=3, column=1, columnspan=3, sticky="w", pady=2)
        
        # Row 4: Hardware version
        ttk.Label(info_grid, text="Hardware:", font=('Arial', 9, 'bold')).grid(row=4, column=0, sticky="w", pady=2)
        self.hw_version_var = tk.StringVar(value="")
        ttk.Label(info_grid, textvariable=self.hw_version_var, font=('Arial', 9), width=8).grid(row=4, column=1, sticky="w", pady=2)
        
        # Row 5: Hardware UID
        ttk.Label(info_grid, text="Hardware UID:", font=('Arial', 9, 'bold')).grid(row=5, column=0, sticky="w", pady=2)
        self.hw_uid_var = tk.StringVar(value="")
        ttk.Label(info_grid, textvariable=self.hw_uid_var, font=('Arial', 8)).grid(row=5, column=1, columnspan=5, sticky="w", pady=2)
        
        # Configure grid columns to be responsive
        for i in range(6):
            info_grid.columnconfigure(i, weight=1)
        
        # Node controls section
        controls_frame = ttk.LabelFrame(main_frame, text="Node Controls", padding="10")
        controls_frame.pack(fill="x", pady=(0, 10))
        
        # Control buttons in a grid
        controls_grid = ttk.Frame(controls_frame)
        controls_grid.pack(fill="x", padx=5, pady=5)
        
        self.restart_btn = ttk.Button(controls_grid, text="Restart Node", 
                                    command=self.on_restart, state="disabled")
        self.restart_btn.grid(row=0, column=0, padx=5, pady=2, sticky="w")
        
        self.transport_stats_btn = ttk.Button(controls_grid, text="Get Transport Stats", 
                                            command=self.on_get_transport_stats, state="disabled")
        self.transport_stats_btn.grid(row=0, column=1, padx=5, pady=2, sticky="w")
        
        self.firmware_update_btn = ttk.Button(controls_grid, text="Update Firmware", 
                                            command=self.on_update_firmware, state="disabled")
        self.firmware_update_btn.grid(row=0, column=2, padx=5, pady=2, sticky="w")
        
        self.get_node_info_btn = ttk.Button(controls_grid, text="Refresh Node Info", 
                                          command=self.on_refresh_node_info, state="disabled")
        self.get_node_info_btn.grid(row=0, column=3, padx=5, pady=2, sticky="w")
        
        # Parameter management section
        param_frame = ttk.LabelFrame(main_frame, text="Configuration Parameters", padding="10")
        param_frame.pack(fill="both", expand=True, pady=(0, 10))
        
        # Parameter buttons with progress indicator
        param_buttons_frame = ttk.Frame(param_frame)
        param_buttons_frame.pack(fill="x", pady=5)
        
        self.fetch_btn = ttk.Button(param_buttons_frame, text="Fetch All Parameters", 
                                  command=self.on_fetch_all_params)
        self.fetch_btn.pack(side="left", padx=(0, 5))
        
        self.store_btn = ttk.Button(param_buttons_frame, text="Store All Parameters", 
                                  command=self.on_store_all_params, state="disabled")
        self.store_btn.pack(side="left", padx=(0, 5))
        
        self.erase_btn = ttk.Button(param_buttons_frame, text="Erase All Parameters", 
                                  command=self.on_erase_all_params, state="disabled")
        self.erase_btn.pack(side="left", padx=(0, 5))
        
        ttk.Button(param_buttons_frame, text="Refresh Display", 
                  command=self.on_refresh_params).pack(side="left", padx=(0, 5))
        
        # Progress indicator
        self.progress_var = tk.StringVar(value="Ready")
        ttk.Label(param_buttons_frame, textvariable=self.progress_var).pack(side="left", padx=(20, 0))
        
        # Parameters treeview
        param_tree_frame = ttk.Frame(param_frame)
        param_tree_frame.pack(fill="both", expand=True, pady=5)
        
        # Create treeview for parameters
        columns = ("Index", "Name", "Value", "Default", "Min", "Max", "Type")
        self.param_tree = ttk.Treeview(param_tree_frame, columns=columns, show="headings", height=12)
        
        # Configure columns
        column_widths = {"Index": 50, "Name": 120, "Value": 80, "Default": 80, "Min": 60, "Max": 60, "Type": 80}
        for col in columns:
            self.param_tree.heading(col, text=col)
            self.param_tree.column(col, width=column_widths.get(col, 100))
        
        # Add scrollbar
        param_scrollbar = ttk.Scrollbar(param_tree_frame, orient="vertical", command=self.param_tree.yview)
        self.param_tree.configure(yscrollcommand=param_scrollbar.set)
        
        self.param_tree.pack(side="left", fill="both", expand=True)
        param_scrollbar.pack(side="right", fill="y")
        
        # Bind double-click event for parameter editing
        self.param_tree.bind("<Double-1>", self.on_parameter_double_click)
        
        # File operations
        file_frame = ttk.Frame(param_frame)
        file_frame.pack(fill="x", pady=5)
        
        ttk.Button(file_frame, text="Save Parameters To File", 
                  command=self.on_save_params).pack(side="left", padx=(0, 10))
        ttk.Button(file_frame, text="Load Parameters From File", 
                  command=self.on_load_params).pack(side="left", padx=(0, 10))
        ttk.Button(file_frame, text="Import Node Info", 
                  command=self.on_import_node_info).pack(side="left")
        
    def update_node_info(self, node_info):
        """Update node information display"""
        self.current_node_id = node_info.get('node_id')
        
        if node_info:
            # Update basic info
            self.node_id_var.set(f"{node_info.get('node_id', 'N/A')}")
            self.node_name_var.set(node_info.get('name', 'Unknown'))
            
            # Mode with color coding
            mode_map = {0: "OPERATIONAL", 1: "INITIALIZATION", 2: "MAINTENANCE", 
                       3: "SOFTWARE_UPDATE", 7: "OFFLINE"}
            mode_val = node_info.get('mode', 7)
            mode_str = f"{mode_map.get(mode_val, 'UNKNOWN')} ({mode_val})"
            self.mode_var.set(mode_str)
            
            # Health with color coding
            health_map = {0: "OK", 1: "WARNING", 2: "ERROR", 3: "CRITICAL"}
            health_val = node_info.get('health', 3)
            health_str = f"{health_map.get(health_val, 'UNKNOWN')} ({health_val})"
            self.health_var.set(health_str)
            
            # Uptime formatting
            uptime_sec = node_info.get('uptime_sec', 0)
            hours = uptime_sec // 3600
            minutes = (uptime_sec % 3600) // 60
            seconds = uptime_sec % 60
            self.uptime_var.set(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
            
            # Other info
            self.vendor_code_var.set(str(node_info.get('vendor_code', '')))
            self.sw_version_var.set(node_info.get('software_version', 'Unknown'))
            self.hw_version_var.set(node_info.get('hardware_version', 'Unknown'))
            
            # Format hardware UID
            hw_uid = node_info.get('hardware_uid', '')
            if isinstance(hw_uid, (list, tuple)):
                hw_uid = ' '.join(f"{b:02X}" for b in hw_uid)
            self.hw_uid_var.set(hw_uid)
            # Enable controls
            self.restart_btn.config(state="normal")
            self.transport_stats_btn.config(state="normal")
            self.firmware_update_btn.config(state="normal")
            self.get_node_info_btn.config(state="normal")
            self.fetch_btn.config(state="normal")     
        else:
            self.clear_node_info()
            
    def clear_node_info(self):
        """Clear node information display"""
        self.current_node_id = None
        self.node_id_var.set("[Not Selected]")
        self.node_name_var.set("")
        self.mode_var.set("UNKNOWN")
        self.health_var.set("UNKNOWN")
        self.uptime_var.set("0:00:00")
        self.vendor_code_var.set("")
        self.sw_version_var.set("")
        self.hw_version_var.set("")
        self.hw_uid_var.set("")
        
        # Disable controls
        self.restart_btn.config(state="disabled")
        self.transport_stats_btn.config(state="disabled")
        self.firmware_update_btn.config(state="disabled")
        self.get_node_info_btn.config(state="disabled")
        self.fetch_btn.config(state="disabled")
        self.store_btn.config(state="disabled")
        self.erase_btn.config(state="disabled")
        
        # Clear parameters
        self.clear_parameters()
        
    def clear_parameters(self):
        """Clear parameters treeview"""
        for item in self.param_tree.get_children():
            self.param_tree.delete(item)
        self.node_parameters.clear()
        self.param_index = 0
        self.progress_var.set("Ready")
        
    def on_restart(self):
        """Handle restart button click"""
        if self.current_node_id:
            port = self.gui.get_selected_port()
            if port and port in self.gui.comm_modules:
                comm_module = self.gui.comm_modules[port]
                success = comm_module.send_Restart_node_request(self.current_node_id)
                if success:
                    self.gui.log_message(f"Sent restart command to node {self.current_node_id}")
                    messagebox.showinfo("Success", f"Restart command sent to node {self.current_node_id}")
                else:
                    self.gui.log_message(f"Failed to send restart command to node {self.current_node_id}")
                    messagebox.showerror("Error", f"Failed to send restart command to node {self.current_node_id}")
                    
    def on_get_transport_stats(self):
        """Handle get transport stats button click"""
        if self.current_node_id:
            self.gui.log_message(f"Getting transport stats from node {self.current_node_id}")
            # TODO: Implement transport stats logic
            messagebox.showinfo("Info", "Transport stats feature not yet implemented")
            
    def on_update_firmware(self):
        if not self.current_node_id:
            messagebox.showwarning("Warning", "No node selected")
            return

        filename = filedialog.askopenfilename(
            title="Select Firmware File",
            filetypes=[("Firmware files", "*.bin *.hex"), ("All files", "*.*")]
        )
        if not filename:
            return

        port = self.gui.get_selected_port()
        if not port or port not in self.gui.comm_modules:
            messagebox.showerror("Error", "No valid communication port available")
            return

        comm_module = self.gui.comm_modules[port]
        success = comm_module.send_firmware_update_request(self.current_node_id, filename)
        if success:
            self.gui.log_message(f"Firmware update initiated for node {self.current_node_id} with {filename}")
            messagebox.showinfo("Info", "Firmware update request sent. Node may reboot to apply.")
        else:
            self.gui.log_message(f"Failed to send firmware update request to node {self.current_node_id}")
            messagebox.showerror("Error", "Failed to send firmware update request.")
                
    def on_refresh_node_info(self):
        """Refresh node information"""
        if self.current_node_id:
            port = self.gui.get_selected_port()
            if port and port in self.gui.comm_modules:
                comm_module = self.gui.comm_modules[port]
                success = comm_module.send_get_node_info_request(self.current_node_id)
                if success:
                    self.gui.log_message(f"Refreshing info for node {self.current_node_id}")
                else:
                    self.gui.log_message(f"Failed to refresh info for node {self.current_node_id}")
                    
    def on_fetch_all_params(self):
        """Fetch all parameters from node using UAVCAN GetSet protocol"""
        if not self.current_node_id:
            messagebox.showwarning("Warning", "No node selected")
            return
            
        if self.is_fetching_params:
            messagebox.showinfo("Info", "Parameter fetch already in progress")
            return
            
        port = self.gui.get_selected_port()
        if not port or port not in self.gui.comm_modules:
            messagebox.showerror("Error", "No valid port selected")
            return
            
        self.clear_parameters()
        self.is_fetching_params = True
        self.fetch_btn.config(state="disabled")
        self.progress_var.set("Starting parameter fetch...")
        
        self.gui.log_message(f"Starting parameter fetch for node {self.current_node_id}")
        
        # Start parameter fetch in a separate thread
        threading.Thread(target=self._fetch_parameters_worker, args=(port,), daemon=True).start()
        
    def _fetch_parameters_worker(self, port):
        """Worker thread to fetch parameters sequentially with improved handling"""
        try:
            comm_module = self.gui.comm_modules[port]
            max_attempts = 15  # Increased maximum parameters
            found_parameters = 0
            consecutive_empty = 0
            max_consecutive_empty = 5  # Stop after 5 empty responses  
            for index in range(max_attempts):
                if not self.is_fetching_params:
                    break
                self.progress_var.set(f"Fetching parameter {index}...")
                # Clear previous responses
                comm_module.get_received_messages()
                
                # Send parameter get request
                success = comm_module.send_parameter_get_request(self.current_node_id, index)
                
                if success:
                    # Wait for response with timeout
                    response_received = self._wait_for_parameter_response(comm_module, index, timeout=2)  # Increased timeout
                    if response_received:
                        found_parameters += 1
                        consecutive_empty = 0
                    else:
                        consecutive_empty += 1

                        # Stop if we get too many consecutive empty responses
                        if consecutive_empty >= max_consecutive_empty:
                            break
                else:
                    consecutive_empty += 1
                    if consecutive_empty >= max_consecutive_empty:
                        break
                    
                # Small delay between requests
                # time.sleep(1)  # Increased delay
                
            if found_parameters > 0:
                self.progress_var.set(f"Fetch complete. Found {found_parameters} parameters")
                self.store_btn.config(state="normal")
                self.erase_btn.config(state="normal")
                # self.gui.log_message(f"Parameter fetch complete. Found {found_parameters} parameters")
            else:
                self.progress_var.set("No parameters found")
                # self.gui.log_message("No parameters received from node")
            
        except Exception as e:
            error_msg = f"Error in parameter fetch: {str(e)}"
            self.gui.log_message(error_msg)
            self.progress_var.set(f"Error: {str(e)}")
            messagebox.showerror("Error", error_msg)
        finally:
            self.is_fetching_params = False
            self.fetch_btn.config(state="normal")
    
    def _wait_for_parameter_response(self, comm_module, expected_index, timeout=2.0):
        """Wait for parameter response with timeout"""
        start_time = time.time()
        check_count = 0
        
        while time.time() - start_time < timeout:
            check_count += 1
            # Check for new messages
            messages = comm_module.get_received_messages()
            for msg in messages:
                if self._handle_parameter_response(msg, expected_index):
                    return True
            time.sleep(0.01)
            
        return False
        
    def _handle_parameter_response(self, message, expected_index):
        """Handle parameter response message with improved recognition"""
        try:
            if not isinstance(message, dict):
                return False
            data_type_id = message.get('data_type_id')
            decoded_data = message.get('decoded_data', {})
            source_node = message.get('source_node_id')
            self.gui.log_message(f"Checking message from node {source_node}, data_type_id: {data_type_id}")
            # Check if this is from our target node
            if source_node != self.current_node_id:
                return False
            # Improved parameter response detection
            is_param_response = (
                data_type_id == 11 or  # UAVCAN parameter GetSet ID
                'name' in decoded_data or  # Has parameter name field
                'value' in decoded_data or  # Has value field
                'default_value' in decoded_data  # Has default value field
            )
            if is_param_response:
                # Extract parameter information
                param_name = decoded_data.get('name', '')
                if isinstance(param_name, (list, tuple)):
                    # Convert byte array to string
                    param_name = ''.join(chr(b) for b in param_name if b != 0)
                elif param_name is None:
                    param_name = ''
                param_value = decoded_data.get('value', {})
                default_value = decoded_data.get('default_value', {})
                min_value = decoded_data.get('min_value', {})
                max_value = decoded_data.get('max_value', {})
                self.gui.log_message(f"Found valid parameter response: name='{param_name}', value={param_value}")
                # Extract values based on type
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
        
    def _add_parameter_to_tree(self, index, name, value, default, min_val, max_val, value_type):
        """Add parameter to treeview (called in main thread)"""
        if name and name != "N/A":  # Only add if we have a valid parameter name
            self.param_tree.insert("", "end", values=(
                index, name, value, default, min_val, max_val, value_type
            ))
            
            # Store in parameters dictionary
            self.node_parameters[name] = {
                'index': index,
                'value': value,
                'default': default,
                'min': min_val,
                'max': max_val,
                'type': value_type
            }
            
            self.param_index = index + 1
            
    
    def on_store_all_params(self):
        """Store all modified parameters to node"""
        if not self.node_parameters:
            messagebox.showwarning("Warning", "No parameters to store")
            return
            
        modified_params = []
        for name, param_info in self.node_parameters.items():
            # Check if value differs from default
            # if param_info['value'] != param_info['default']:
            #     modified_params.append((name, param_info))
            # if not self._values_are_equal(param_info['value'], param_info['default'], param_info['type']):
            modified_params.append((name, param_info))
                
        if not modified_params:
            messagebox.showinfo("Info", "No modified parameters to store")
            return
            
        if messagebox.askyesno("Confirm Store", 
                             f"Store {len(modified_params)} modified parameters to node {self.current_node_id}?"):
            self._store_parameters_worker(modified_params)
            
    def _store_parameters_worker(self, modified_params):
        try:
            port = self.gui.get_selected_port()
            if not port or port not in self.gui.comm_modules:
                return  
            comm_module = self.gui.comm_modules[port]
            self.is_storing_params = True
            self.store_btn.config(state="disabled")
            
            success_count = 0
            total_count = len(modified_params)
            results = []  # Track results for each parameter
            
            for i, (name, param_info) in enumerate(modified_params):
                if not self.is_storing_params:
                    break
                    
                self.progress_var.set(f"Storing parameter {i+1}/{total_count}: {name}")
                
                # Send parameter set request and wait for response
                success = self._send_and_wait_for_parameter_response(
                    comm_module, name, param_info['value'], param_info['type']
                )
                
                if success:
                    self.gui.log_message(f"Parameter {name} successfully set to {param_info['value']}")
                    success_count += 1
                    results.append((name, True, "Success"))
                else:
                    self.gui.log_message(f"Failed to set parameter {name} to {param_info['value']}")
                    results.append((name, False, "Timeout or error"))
                
                # Small delay between requests
                time.sleep(1)
                
            # Show detailed results
            self._show_store_results(success_count, total_count, results)
            
        except Exception as e:
            self.gui.log_message(f"Error storing parameters: {str(e)}")
            messagebox.showerror("Error", f"Failed to store parameters: {str(e)}")
        finally:
            self.is_storing_params = False
            self.store_btn.config(state="normal")

    def _send_and_wait_for_parameter_response(self, comm_module, name, value, value_type):
        """Send parameter set request and wait for verification response"""
        try:
            # Clear any previous messages
            comm_module.get_received_messages()
            
            # Send the parameter set request
            success = comm_module.send_parameter_set_request(
                self.current_node_id, 
                name, 
                value,
                value_type
            )
            
            if not success:
                return False
                
            # Wait for the response with timeout
            start_time = time.time()
            timeout = 3.0
            
            while time.time() - start_time < timeout:
                # Check for new messages
                messages = comm_module.get_received_messages()
                for msg in messages:
                    if self._is_parameter_set_response(msg, name, value):
                        return True
                time.sleep(0.05)
                
            return False  # Timeout
            
        except Exception as e:
            self.gui.log_message(f"Error in parameter set verification: {e}")
            return False

    def _is_parameter_set_response(self, message, expected_name, expected_value):
        """Check if this message is a successful parameter set response"""
        try:
            if not isinstance(message, dict):
                return False
            data_type_id = message.get('data_type_id')
            decoded_data = message.get('decoded_data', {})
            source_node = message.get('source_node_id')
            # Check if this is a parameter response from our target node
            if data_type_id != 11 or source_node != self.current_node_id:
                return False
            # Check if it's a set response
            response_type = decoded_data.get('response_type')
            if response_type != 'set':
                return False
            # Check parameter name
            param_name = decoded_data.get('name', '')
            if isinstance(param_name, (list, tuple)):
                param_name = ''.join(chr(b) for b in param_name if b != 0)
            if param_name != expected_name:
                return False
            # ✅ Fix: Compare against the original expected_value, not the stringified version
            actual_value = decoded_data.get('value', '')
            # Normalize both to string for comparison (since GUI stores values as strings)
            return str(actual_value) == str(expected_value)
        except Exception as e:
            self.gui.log_message(f"Error checking parameter response: {e}")
            return False

    def _show_store_results(self, success_count, total_count, results):
        """Show detailed results of parameter store operation"""
        if success_count == total_count:
            self.progress_var.set(f"Store complete: {success_count}/{total_count} successful")
            messagebox.showinfo("Success", f"All {success_count} parameters stored successfully!")
        else:
            # Create detailed error message
            error_details = "\n".join([f"  • {name}: {reason}" for name, success, reason in results if not success])
            self.progress_var.set(f"Store complete: {success_count}/{total_count} successful")
            
            if success_count > 0:
                messagebox.showwarning("Partial Success", 
                    f"Stored {success_count}/{total_count} parameters successfully.\n\n"
                    f"Failed parameters:\n{error_details}")
            else:
                messagebox.showerror("Failed", 
                    f"Failed to store any parameters.\n\n"
                    f"Failed parameters:\n{error_details}")
            
    def on_erase_all_params(self):
        """Erase all parameters from node (restore to defaults)"""
        if not self.current_node_id:
            messagebox.showwarning("Warning", "No node selected")
            return

        if not messagebox.askyesno(
            "Confirm Erase",
            f"Are you sure you want to erase all parameters from node {self.current_node_id}?\n"
            "This will reset all parameters to their factory default values and cannot be undone."
        ):
            return

        self.gui.log_message(f"Sending erase command to node {self.current_node_id}...")
        self.progress_var.set("Erasing parameters...")

        port = self.gui.get_selected_port()
        if not port or port not in self.gui.comm_modules:
            messagebox.showerror("Error", "No valid communication port available")
            self.progress_var.set("Ready")
            return

        comm_module = self.gui.comm_modules[port]
        success = comm_module.send_parameter_erase_request(self.current_node_id)

        if success:
            self.gui.log_message(f"Parameter erase command sent to node {self.current_node_id}")
            messagebox.showinfo("Success", "Parameter erase command sent. Node will reset parameters to defaults.")
            # Use self.gui.root, not self.root
            self.gui.root.after(2000, self.on_fetch_all_params)
        else:
            self.gui.log_message(f"Failed to send erase command to node {self.current_node_id}")
            messagebox.showerror("Error", "Failed to send parameter erase command.")

        self.progress_var.set("Ready")
            
    def on_refresh_params(self):
        """Refresh parameters display"""
        if self.node_parameters:
            # Just update the display without refetching
            self.progress_var.set(f"Displaying {len(self.node_parameters)} parameters")
        else:
            messagebox.showinfo("Info", "No parameters to refresh. Use 'Fetch All Parameters' first.")
            
    def on_parameter_double_click(self, event):
        """Handle double-click on parameter for editing"""
        if not self.current_node_id:
            return
            
        item = self.param_tree.selection()
        if item:
            item = item[0]
            values = self.param_tree.item(item, 'values')
            if values:
                self.edit_parameter(item, values)
    def _validate_parameter_value(self, value, value_type, min_val, max_val):
        """Validate parameter value based on type and range"""
        try:
            if value_type == "int":
                int_value = int(value)
                if min_val != "N/A" and max_val != "N/A":
                    min_val_int = int(min_val)
                    max_val_int = int(max_val)
                    if int_value < min_val_int or int_value > max_val_int:
                        messagebox.showerror("Validation Error", 
                                        f"Value must be between {min_val} and {max_val}")
                        return False
                return True
                
            elif value_type == "float":
                float_value = float(value)
                if min_val != "N/A" and max_val != "N/A":
                    min_val_float = float(min_val)
                    max_val_float = float(max_val)
                    if float_value < min_val_float or float_value > max_val_float:
                        messagebox.showerror("Validation Error", 
                                        f"Value must be between {min_val} and {max_val}")
                        return False
                return True
                
            elif value_type == "bool":
                if value.lower() not in ['true', 'false', '0', '1', 'yes', 'no']:
                    messagebox.showerror("Validation Error", 
                                    "Value must be true/false, 0/1, or yes/no")
                    return False
                return True
                
            else:  # string or unknown
                return True  # No validation for strings
                
        except ValueError as e:
            messagebox.showerror("Validation Error", f"Invalid {value_type} value: {value}")
            return False
        except Exception as e:
            messagebox.showerror("Validation Error", f"Error validating value: {str(e)}")
            return False            
    def edit_parameter(self, item, values):
        """Edit parameter value with validation"""
        index, name, current_value, default, min_val, max_val, value_type = values
        
        # Create edit dialog
        dialog = tk.Toplevel(self)
        dialog.title(f"Edit Parameter: {name}")
        dialog.geometry("400x200")
        dialog.transient(self)
        dialog.grab_set()
        
        ttk.Label(dialog, text=f"Parameter: {name}", font=('Arial', 10, 'bold')).pack(pady=10)
        
        info_text = f"Type: {value_type} | Default: {default} | Range: {min_val} - {max_val}"
        ttk.Label(dialog, text=info_text).pack(pady=5)
        
        value_frame = ttk.Frame(dialog)
        value_frame.pack(pady=10)
        
        ttk.Label(value_frame, text="Value:").pack(side="left", padx=(0, 10))
        value_var = tk.StringVar(value=current_value)
        value_entry = ttk.Entry(value_frame, textvariable=value_var, width=20)
        value_entry.pack(side="left")
        value_entry.focus()
        value_entry.select_range(0, tk.END)
        
        def save_value():
            new_value = value_var.get()
            
            # Validate based on type
            if not self._validate_parameter_value(new_value, value_type, min_val, max_val):
                return
                
            # Update treeview
            self.param_tree.item(item, values=(
                index, name, new_value, default, min_val, max_val, value_type
            ))
            
            # Update stored parameters
            if name in self.node_parameters:
                self.node_parameters[name]['value'] = new_value
                
            self.gui.log_message(f"Parameter {name} changed to {new_value}")
            dialog.destroy()
            
                
        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)
        
        ttk.Button(button_frame, text="Save", command=save_value).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Reset to Default", 
                  command=lambda: value_var.set(default)).pack(side="left", padx=5)
        
        # Bind Enter key to save
        dialog.bind('<Return>', lambda e: save_value())
        
    def on_save_params(self):
        """Save parameters to file"""
        if not self.node_parameters:
            messagebox.showwarning("Warning", "No parameters to save")
            return
            
        filename = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("YAML files", "*.yaml"), ("All files", "*.*")],
            title="Save Parameters As"
        )
        if filename:
            try:
                # Create parameter data structure
                param_data = {
                    'node_id': self.current_node_id,
                    'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
                    'parameters': self.node_parameters
                }
                
                # Save as JSON
                with open(filename, 'w') as f:
                    import json
                    json.dump(param_data, f, indent=2)
                    
                self.gui.log_message(f"Parameters saved to {filename}")
                messagebox.showinfo("Success", f"Parameters saved to {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save parameters: {str(e)}")
                self.gui.log_message(f"Error saving parameters: {str(e)}")
                
    def on_load_params(self):
        """Load parameters from file"""
        filename = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json"), ("YAML files", "*.yaml"), ("All files", "*.*")],
            title="Load Parameters From File"
        )
        if filename:
            try:
                with open(filename, 'r') as f:
                    import json
                    param_data = json.load(f)
                
                # Clear current parameters
                self.clear_parameters()
                
                # Load parameters from file
                loaded_params = param_data.get('parameters', {})
                for name, param_info in loaded_params.items():
                    self.param_tree.insert("", "end", values=(
                        param_info.get('index', 0),
                        name,
                        param_info.get('value', ''),
                        param_info.get('default', ''),
                        param_info.get('min', ''),
                        param_info.get('max', ''),
                        param_info.get('type', 'unknown')
                    ))
                
                self.node_parameters = loaded_params
                self.progress_var.set(f"Loaded {len(loaded_params)} parameters from file")
                self.gui.log_message(f"Parameters loaded from {filename}")
                messagebox.showinfo("Success", f"Loaded {len(loaded_params)} parameters from file")
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load parameters: {str(e)}")
                self.gui.log_message(f"Error loading parameters: {str(e)}")
                
    def on_import_node_info(self):
        """Import node information from file"""
        filename = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Import Node Information"
        )
        if filename:
            try:
                # TODO: Implement node info import logic
                self.gui.log_message(f"Importing node info from {filename}")
                messagebox.showinfo("Info", "Node info import feature not yet implemented")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to import node info: {str(e)}")
                self.gui.log_message(f"Error importing node info: {str(e)}")



class NodeLoggingFrame(ttk.Frame):
    def __init__(self, parent, gui):
        super().__init__(parent)
        self.gui = gui
        self.log_files = {}  # {node_id: file_handle}
        self.log_display_data = {}  # {node_id: [log_entries]}
        self.display_filters = {}
        self.port_filters = {}
        self.freeze_display = False  # New: Track freeze state
        self.pending_messages = []   # New: Store messages while frozen
        self.setup_ui()
        
    def setup_ui(self):
        # Main frame
        main_frame = ttk.LabelFrame(self, text="Node Message Logging", padding="10")
        main_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Controls frame
        controls_frame = ttk.Frame(main_frame)
        controls_frame.pack(fill="x", pady=(0, 10))
        
        # Node selection for logging
        ttk.Label(controls_frame, text="Node ID:").grid(row=0, column=0, sticky="w")
        self.log_node_id_var = tk.StringVar()
        self.log_node_combo = ttk.Combobox(controls_frame, textvariable=self.log_node_id_var, width=10)
        self.log_node_combo.grid(row=0, column=1, padx=5, sticky="w")
        
        # Log directory selection
        ttk.Label(controls_frame, text="Log Directory:").grid(row=0, column=2, sticky="w", padx=(20,0))
        self.log_dir_var = tk.StringVar(value="node_logs")
        ttk.Entry(controls_frame, textvariable=self.log_dir_var, width=20).grid(row=0, column=3, padx=5, sticky="w")
        ttk.Button(controls_frame, text="Browse", command=self.browse_log_dir).grid(row=0, column=4, padx=5, sticky="w")
        
        # Logging controls
        self.start_log_btn = ttk.Button(controls_frame, text="Start Logging", 
                                      command=self.start_logging)
        self.start_log_btn.grid(row=0, column=5, padx=5, sticky="w")
        
        self.stop_log_btn = ttk.Button(controls_frame, text="Stop Logging", 
                                     command=self.stop_logging, state="disabled")
        self.stop_log_btn.grid(row=0, column=6, padx=5, sticky="w")
        
        ttk.Button(controls_frame, text="Clear Display", 
                  command=self.clear_log_display).grid(row=0, column=7, padx=5, sticky="w")
        
       # ... (inside the setup_ui method of NodeLoggingFrame)

        # NEW: Freeze Display button
        self.freeze_btn = ttk.Button(controls_frame, text="Freeze Display", 
                                command=self.toggle_freeze_display)
        self.freeze_btn.grid(row=0, column=7, padx=5, sticky="w")

        # FIX: Add the missing pending_indicator label
        self.pending_indicator = ttk.Label(controls_frame, text="")
        self.pending_indicator.grid(row=0, column=8, padx=5, sticky="w")

        # FIX: Shift 'Clear Display' button one column to the right
        ttk.Button(controls_frame, text="Clear Display", 
                command=self.clear_log_display).grid(row=0, column=9, padx=5, sticky="w")

        # FIX: Shift the status label one column to the right
        self.log_status_var = tk.StringVar(value="Logging: Not Started")
        ttk.Label(controls_frame, textvariable=self.log_status_var).grid(row=0, column=10, padx=(20,0), sticky="w")
        
        # Display Filters Section
        self.setup_display_filters(main_frame)
        
        # Log display frame
        display_frame = ttk.LabelFrame(main_frame, text="Logged Messages", padding="10")
        display_frame.pack(fill="both", expand=True)

        
        # Create notebook for different node logs
        self.log_notebook = ttk.Notebook(display_frame)
        self.log_notebook.pack(fill="both", expand=True)
        
        # Default tab for all nodes
        self.all_nodes_frame = ttk.Frame(self.log_notebook)
        self.log_notebook.add(self.all_nodes_frame, text="All Nodes")
        
        # Text widget for all nodes log
        self.all_nodes_text = scrolledtext.ScrolledText(self.all_nodes_frame, height=15, state="disabled")
        self.all_nodes_text.pack(fill="both", expand=True)
        
        # Configure tags for different message types
        self.setup_log_text_tags()
    
    # def toggle_freeze_display(self):
    #     """Toggle freeze display state"""
    #     self.freeze_display = not self.freeze_display
        
    #     if self.freeze_display:
    #         # Freeze display
    #         self.freeze_btn.config(text="Resume Display")
    #         self.pending_indicator.config(text=f"Display Frozen - {len(self.pending_messages)} messages pending")
    #         self.gui.log_message("Log display frozen")
    #     else:
    #         # Resume display - show all pending messages
    #         self.freeze_btn.config(text="Freeze Display")
    #         self.pending_indicator.config(text="")
    #         self.gui.log_message(f"Log display resumed - processing {len(self.pending_messages)} pending messages")
            
    #         # Process all pending messages
    #         for message_data in self.pending_messages:
    #             self._process_single_message(message_data)
            
    #         # Clear pending messages
    #         self.pending_messages.clear()
    def toggle_freeze_display(self):
        """Toggle freeze display state"""
        self.freeze_display = not self.freeze_display
        
        if self.freeze_display:
            # Freeze display
            self.freeze_btn.config(text="Resume Display")
            self.pending_indicator.config(text=f"Display Frozen - {len(self.pending_messages)} messages pending")
            self.gui.log_message("Log display frozen")
        else:
            # Resume display - show all pending messages
            self.freeze_btn.config(text="Freeze Display")
            self.pending_indicator.config(text="")
            self.gui.log_message(f"Log display resumed - processing {len(self.pending_messages)} pending messages")
            
            # Process all pending messages
            for message_data in self.pending_messages:
                self._process_single_message(message_data)
            
            # Clear pending messages
            self.pending_messages.clear()

    # =======================================================================
    # ADD THIS NEW METHOD TO YOUR CLASS
    # =======================================================================
    def _process_single_message(self, message_data):
        """
        Process and display a single log message.
        This method is called to display messages that were pending
        while the display was frozen.
        Assumes message_data is a tuple: (timestamp, level, text)
        """
        try:
            # Unpack the message data
            timestamp, level, text = message_data
            
            # Format the message string
            log_line = f"{timestamp} - {level} - {text}\n"
            
            # Enable the text widget for editing
            self.all_nodes_text.config(state="normal")
            
            # Insert the message at the end and apply the level as a tag for coloring
            self.all_nodes_text.insert(tk.END, log_line, level)
            
            # Disable the text widget again to prevent user editing
            self.all_nodes_text.config(state="disabled")
            
            # Auto-scroll to the bottom to show the latest message
            self.all_nodes_text.see(tk.END)
            
        except Exception as e:
            # Log an error if processing fails, but don't crash the application
            # print(f"Error processing single message: {e}")
            self.gui.log_message(f"Error processing log message: {e}")

    # ... (rest of your methods) ...

    def setup_display_filters(self, parent):
        """Setup display filters for message types and ports"""
        # Message type filters
        filter_frame = ttk.LabelFrame(parent, text="Message Type Filters", padding="5")
        filter_frame.pack(fill="x", pady=(0, 5))
        
        self.display_filters = {}
        filter_row = 0
        filter_col = 0
        filter_types = [
            "NodeStatus", "PowerCircuitStatus", "GNSSFix", "GNSSFix2", "BatteryInfo",
            "DeviceTemperature", "CameraGimbalStatus", "StaticTemperature", "StaticPressure",
            "RawAirData", "Sideslip", "AngleOfAttack", "IndicatedAirspeed", "TrueAirspeed",
            "RawIMU", "MagneticFieldStrength", "MagneticFieldStrength2", "AHRS_Solution",
            "ActuatorStatus", "Status", "Panic"
        ]
        
        for msg_type in filter_types:
            var = tk.BooleanVar(value=True)
            self.display_filters[msg_type] = var
            cb = ttk.Checkbutton(filter_frame, text=msg_type, variable=var,
                               command=self.apply_filters)
            cb.grid(row=filter_row, column=filter_col, padx=5, pady=2, sticky="w")
            filter_col += 1
            if filter_col >= 8:
                filter_col = 0
                filter_row += 1
        
        # Filter control buttons
        filter_buttons = ttk.Frame(filter_frame)
        filter_buttons.grid(row=filter_row+1, column=0, columnspan=8, pady=5)
        
        ttk.Button(filter_buttons, text="Select All", 
                  command=self.select_all_message_filters).pack(side="left", padx=5)
        ttk.Button(filter_buttons, text="Clear All", 
                  command=self.clear_all_message_filters).pack(side="left", padx=5)
        ttk.Button(filter_buttons, text="Apply Filters", 
                  command=self.apply_filters).pack(side="left", padx=5)
        
        # Port Filters
        port_filter_frame = ttk.LabelFrame(parent, text="Port Filters", padding="5")
        port_filter_frame.pack(fill="x", pady=(0, 5))
        
        self.port_filter_container = ttk.Frame(port_filter_frame)
        self.port_filter_container.pack(fill="x")
        
        # Port filter buttons
        port_buttons = ttk.Frame(port_filter_frame)
        port_buttons.pack(fill="x", pady=(5, 0))
        
        ttk.Button(port_buttons, text="Select All Ports", 
                  command=self.select_all_port_filters).pack(side="left", padx=5)
        ttk.Button(port_buttons, text="Clear All Ports", 
                  command=self.clear_all_port_filters).pack(side="left", padx=5)
        ttk.Button(port_buttons, text="Refresh Ports", 
                  command=self.update_port_filters).pack(side="left", padx=5)
    
    def update_port_filters(self):
        """Update port filters based on connected ports"""
        try:
            # Clear current port filters
            for widget in self.port_filter_container.winfo_children():
                widget.destroy()
            
            self.port_filters = {}
            
            # Get connected ports from main GUI
            connected_ports = getattr(self.gui, 'connected_ports', set())
            
            if not connected_ports:
                # Show message when no ports are connected
                no_ports_label = ttk.Label(self.port_filter_container, text="No ports connected", foreground="gray")
                no_ports_label.grid(row=0, column=0, padx=5, pady=2, sticky="w")
                return
            
            # Create checkbox for each connected port
            for i, port in enumerate(sorted(connected_ports)):
                var = tk.BooleanVar(value=True)
                self.port_filters[port] = var
                cb = ttk.Checkbutton(self.port_filter_container, text=port, variable=var,
                                command=self.apply_filters)
                cb.grid(row=0, column=i, padx=5, pady=2, sticky="w")
                
            # Force update of the display
            self.port_filter_container.update_idletasks()
            
        except Exception as e:
            self.gui.log_message(f"Error updating port filters: {e}")
    
    def select_all_message_filters(self):
        """Select all message type filters"""
        for var in self.display_filters.values():
            var.set(True)
        self.apply_filters()
    
    def clear_all_message_filters(self):
        """Clear all message type filters"""
        for var in self.display_filters.values():
            var.set(False)
        self.apply_filters()
    
    def select_all_port_filters(self):
        """Select all port filters"""
        for var in self.port_filters.values():
            var.set(True)
        self.apply_filters()
    
    def clear_all_port_filters(self):
        """Clear all port filters"""
        for var in self.port_filters.values():
            var.set(False)
        self.apply_filters()
    
    def apply_filters(self):
        """Apply current filters to the log display"""
        try:
            # Clear and rebuild the display with filtered messages
            self.all_nodes_text.config(state="normal")
            self.all_nodes_text.delete(1.0, tk.END)
            self.all_nodes_text.config(state="disabled")
            
            # Re-display all stored messages that pass the filters
            for node_id, log_entries in self.log_display_data.items():
                for log_entry in log_entries:
                    # Extract message type from log entry
                    message_type = self._extract_message_type(log_entry)
                    port = self._extract_port(log_entry)
                    
                    # Check filters
                    if not self._passes_filters(message_type, port):
                        continue
                    
                    # Display the message
                    self._display_log_entry(log_entry, message_type, node_id)
                    
        except Exception as e: # print(f"Error applying filters: {e}")
            self.gui.log_message(f"Error applying filters: {e}")
    
    def _extract_message_type(self, log_entry):
        """Extract message type from log entry"""
        # Log entry format: "HH:MM:SS.mmm | MessageType | Node XXX | Data"
        parts = log_entry.split('|')
        if len(parts) >= 2:
            return parts[1].strip()
        return "Unknown"
    
    def _extract_port(self, log_entry):
        """Extract port from log entry"""
        # Log entry format: "HH:MM:SS.mmm | MessageType | Node XXX | Data"
        # For port information, we need to check if it's in the format that includes port
        # If the log was created with port information, it would be: "[PORT] From Node XXX"
        if '[' in log_entry and ']' in log_entry:
            start = log_entry.find('[') + 1
            end = log_entry.find(']')
            if start < end:
                return log_entry[start:end]
        return "Unknown"
    
    def _passes_filters(self, message_type, port):
        """Check if a message passes the current filters"""
        # Check message type filter
        if message_type in self.display_filters:
            if not self.display_filters[message_type].get():
                return False
        
        # Check port filter
        if port in self.port_filters:
            if not self.port_filters[port].get():
                return False
        
        return True
    
    def _display_log_entry(self, log_entry, message_type, node_id):
        """Display a log entry in the appropriate text widget"""
        # Update all nodes display
        self.all_nodes_text.config(state="normal")
        self.all_nodes_text.insert(tk.END, log_entry + "\n", message_type)
        self.all_nodes_text.see(tk.END)
        self.all_nodes_text.config(state="disabled")
        
        # Update individual node display if it exists
        node_text_attr = f"node_{node_id}_text"
        if hasattr(self, node_text_attr):
            node_text = getattr(self, node_text_attr)
            node_text.config(state="normal")
            node_text.insert(tk.END, log_entry + "\n", message_type)
            node_text.see(tk.END)
            node_text.config(state="disabled")
    
    def setup_log_text_tags(self):
        """Setup color tags for different message types in log display"""
        message_colors = {
            'NodeStatus': 'green',
            'PowerCircuitStatus': 'orange',
            'GNSSFix': 'blue',
            'GNSSFix2': 'magenta',
            'BatteryInfo': 'purple',
            'DeviceTemperature': 'red',
            'Status': 'darkblue',
            'StaticTemperature': 'cyan',
            'RawIMU': 'brown',
            'AHRS_Solution': 'teal',
            'ActuatorStatus': 'olive',
            'CameraGimbalStatus': 'pink',
            'IndicatedAirspeed': 'navy',
            'TrueAirspeed': 'steelblue',
            'ERROR': 'red',
            'WARNING': 'orange',
            'INFO': 'black'
        }
        
        for msg_type, color in message_colors.items():
            self.all_nodes_text.tag_configure(msg_type, foreground=color)
    
    def browse_log_dir(self):
        """Browse for log directory"""
        directory = filedialog.askdirectory(title="Select Log Directory")
        if directory:
            self.log_dir_var.set(directory)
    
    def start_logging(self):
        """Start logging messages for selected node"""
        node_id = self.log_node_id_var.get()
        if not node_id:
            messagebox.showwarning("Warning", "Please select a node ID")
            return
            
        try:
            node_id = int(node_id)
        except ValueError:
            messagebox.showerror("Error", "Invalid node ID")
            return
            
        log_dir = self.log_dir_var.get()
        if not log_dir:
            messagebox.showwarning("Warning", "Please select a log directory")
            return
            
        # Create log directory if it doesn't exist
        import os
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
            
        # Create log file
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        log_filename = os.path.join(log_dir, f"node_{node_id}_{timestamp}.log")
        
        try:
            log_file = open(log_filename, 'w', encoding='utf-8')
            self.log_files[node_id] = log_file
            
            # Write header
            log_file.write(f"# Node {node_id} Message Log\n")
            log_file.write(f"# Started: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            log_file.write(f"# Columns: Timestamp, MessageType, SourceNode, Data\n")
            log_file.write("#" * 80 + "\n")
            log_file.flush()
            
            # Initialize display data
            self.log_display_data[node_id] = []
            
            # Update node combo
            self.update_node_combo()
            
            # Create individual tab for this node if it doesn't exist
            self.create_node_tab(node_id)
            
            # Update port filters
            self.update_port_filters()
            
            self.start_log_btn.config(state="disabled")
            self.stop_log_btn.config(state="normal")
            self.log_status_var.set(f"Logging: Node {node_id}")
            
            self.gui.log_message(f"Started logging messages for node {node_id} to {log_filename}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start logging: {str(e)}")
    
    def stop_logging(self):
        """Stop logging for selected node"""
        node_id = self.log_node_id_var.get()
        if not node_id:
            return
            
        try:
            node_id = int(node_id)
        except ValueError:
            return
            
        if node_id in self.log_files:
            try:
                self.log_files[node_id].close()
                del self.log_files[node_id]
                self.gui.log_message(f"Stopped logging messages for node {node_id}")
            except Exception as e:
                self.gui.log_message(f"Error stopping log for node {node_id}: {str(e)}")
        
        self.start_log_btn.config(state="normal")
        self.stop_log_btn.config(state="disabled")
        self.log_status_var.set("Logging: Not Started")
    
    def create_node_tab(self, node_id):
        """Create a dedicated tab for a node's log messages"""
        # Check if tab already exists
        for tab_id in self.log_notebook.tabs():
            if self.log_notebook.tab(tab_id, "text") == f"Node {node_id}":
                return
                
        # Create new tab
        node_frame = ttk.Frame(self.log_notebook)
        node_text = scrolledtext.ScrolledText(node_frame, height=15, state="disabled")
        node_text.pack(fill="both", expand=True)
        
        # Configure tags
        message_colors = {
            'NodeStatus': 'green',
            'PowerCircuitStatus': 'orange',
            'GNSSFix': 'blue',
            'GNSSFix2': 'magenta',
            'BatteryInfo': 'purple',
            'DeviceTemperature': 'red',
            'Status': 'darkblue',
            'StaticTemperature': 'cyan',
            'RawIMU': 'brown',
            'AHRS_Solution': 'teal',
            'ActuatorStatus': 'olive',
            'CameraGimbalStatus': 'pink',
            'IndicatedAirspeed': 'navy',
            'TrueAirspeed': 'steelblue',
            'ERROR': 'red',
            'WARNING': 'orange',
            'INFO': 'black'
        }
        
        for msg_type, color in message_colors.items():
            node_text.tag_configure(msg_type, foreground=color)
        
        # Store reference
        setattr(self, f"node_{node_id}_text", node_text)
        
        self.log_notebook.add(node_frame, text=f"Node {node_id}")
    
    def log_message(self, message_data):
        if not isinstance(message_data, dict):
            return
        # If display is frozen, store the message and return
        if self.freeze_display:
            self.pending_messages.append(message_data)
            self.pending_indicator.config(text=f"Display Frozen - {len(self.pending_messages)} messages pending")
            return
        source_node = message_data.get('source_node_id')
        data_type_id = message_data.get('data_type_id')
        decoded_data = message_data.get('decoded_data', {})
        timestamp = message_data.get('timestamp', time.time())
        port = message_data.get('port', 'Unknown')
        # Get message type
        message_type = "Unknown"
        for port_check, comm_module in self.gui.comm_modules.items():
            if hasattr(comm_module, 'message_handler'):
                message_type = comm_module.message_handler.get_message_type_by_id(data_type_id) or f"ID:{data_type_id}"
                break
        # Format log entry with port information
        log_entry = self.format_log_entry(timestamp, message_type, source_node, decoded_data, port)
        
        # Store in display data (regardless of filters)
        if source_node not in self.log_display_data:
            self.log_display_data[source_node] = []
        
        self.log_display_data[source_node].append(log_entry)
        
        # Check filters before displaying
        if not self._passes_filters(message_type, port):
            return
        
        # Log to file for this node if logging is enabled
        if source_node in self.log_files:
            try:
                self.log_files[source_node].write(log_entry + "\n")
                self.log_files[source_node].flush()
            except Exception as e:
                self.gui.log_message(f"Error writing to log file for node {source_node}: {str(e)}")
        
        # Update display
        self._display_log_entry(log_entry, message_type, source_node)
    
    def format_log_entry(self, timestamp, message_type, source_node, decoded_data, port):
        """Format a log entry with port information"""
        time_str = time.strftime("%H:%M:%S", time.localtime(timestamp))
        millis = int((timestamp - int(timestamp)) * 1000)
        time_str = f"{time_str}.{millis:03d}"
        
        # Format data based on message type
        data_str = self.format_message_data(message_type, decoded_data)
        
        return f"[{port}] {time_str} | {message_type:>20} | Node {source_node:>3} | {data_str}"
        
    def format_message_data(self, message_type, decoded_data):
        """Format message data for logging"""
        if not decoded_data:
            return "No data"
            
        try:
            if message_type == 'NodeStatus' and decoded_data:
                 # Safely convert Vendor Code to Hexadecimal
                v_code = decoded_data.get('vendor_specific_status_code')
                # If it's an integer, format as 0x00. Otherwise, show 'N/A'
                v_code_hex = f"0x{v_code:02X}" if isinstance(v_code, int) else 'N/A'
                return f"Uptime: {decoded_data.get('uptime_sec', 'N/A')}s, Health: {decoded_data.get('health', 'N/A')}, Mode: {decoded_data.get('mode', 'N/A')} ,Sub-mode: {decoded_data.get('sub_mode', 'N/A')}, Vendor Code: {v_code_hex}"
                # return f"Uptime: {decoded_data.get('uptime_sec', 'N/A')}s, Health: {decoded_data.get('health', 'N/A')}, Mode: {decoded_data.get('mode', 'N/A')} ,Sub-mode: {decoded_data.get('sub_mode', 'N/A')}, Vendor Code: {decoded_data.get('vendor_specific_status_code', 'N/A')}"


            elif message_type == 'PowerCircuitStatus' and decoded_data:
                return f"Circuit: {decoded_data.get('circuit_id', 'N/A')}, Voltage: {decoded_data.get('voltage', 'N/A')}V, Current: {decoded_data.get('current', 'N/A')}A"

            elif message_type == 'Status' and decoded_data:
                bmode = decoded_data.get('Bmode', 'N/A')
                tx_info = decoded_data.get('TxLinkInfo', 'N/A')
                rx_info = decoded_data.get('RxLinkInfo', 'N/A')
                
                result = f"Beacon Mode: {bmode} \n, TX Link: {tx_info} \n, RX Link: {rx_info} \n"
                
                # Local LoRa
                local_lora = decoded_data.get('LocalLoraInfo')
                if local_lora:
                    result += f", Local LoRa - TX: {local_lora.get('frames_tx', 'N/A')}\n, RX: {local_lora.get('frames_rx', 'N/A')}\n, RSSI: {local_lora.get('RSSI', 'N/A')} dBm\n, SNR: {local_lora.get('SNR', 'N/A')} dB \n"
                
                # Local GNSS
                local_gnss = decoded_data.get('LocalGnssInfo')
                if local_gnss:
                    lat = local_gnss.get('longitude_deg')
                    lon = local_gnss.get('latitude_deg')
                    sats = local_gnss.get('sats_used', 'N/A')
                    gstat = local_gnss.get('GNSS_status', 'N/A')
                    if lat is not None and lon is not None:
                        result += f", Local GNSS - Lat: {lat:.6f}°\n, Lon: {lon:.6f}°\n, Sats: {sats}\n, Status: {gstat}\n"
                    else:
                        result += f", Local GNSS - Sats: {sats}\n, Status: {gstat}\n"
                
                # Local Board GNSS
                local_board_gnss = decoded_data.get('LocalBoardGnssInfo')
                if local_board_gnss:
                    lat = local_board_gnss.get('longitude_deg')
                    lon = local_board_gnss.get('latitude_deg')
                    sats = local_board_gnss.get('sats_used', 'N/A')
                    gstat = local_board_gnss.get('GNSS_status', 'N/A')
                    if lat is not None and lon is not None:
                        result += f", Local BOARD GNSS - Lat: {lat:.6f}°\n, Lon: {lon:.6f}°\n, Sats: {sats}\n, Status: {gstat}\n"
                    else:
                        result += f", Local BOARD GNSS - Sats: {sats}\n, Status: {gstat}\n"

                # Remote LoRa
                remote_lora = decoded_data.get('RemoteLoraInfo')
                if remote_lora:
                    result += f", Remote LoRa - TX: {remote_lora.get('frames_tx', 'N/A')}\n, RX: {remote_lora.get('frames_rx', 'N/A')}\n, RSSI: {remote_lora.get('RSSI', 'N/A')} dBm\n, SNR: {remote_lora.get('SNR', 'N/A')} dB\n"
                
                # Remote GNSS
                remote_local_gnss = decoded_data.get('RemoteGnssInfo')
                if remote_local_gnss:
                    lat = remote_local_gnss.get('longitude_deg')
                    lon = remote_local_gnss.get('latitude_deg')
                    sats = remote_local_gnss.get('sats_used', 'N/A')
                    gstat = remote_local_gnss.get('GNSS_status', 'N/A')
                    if lat is not None and lon is not None:
                        result += f", REMOTE Local GNSS - Lat: {lat:.6f}°\n, Lon: {lon:.6f}°\n, Sats: {sats}\n, Status: {gstat}\n"
                    else:
                        result += f", REMOTE Local GNSS - Sats: {sats}\n, Status: {gstat}\n"
                
                # Remote Board GNSS
                remote_local_board_gnss = decoded_data.get('RemoteBoardGnssInfo')
                if remote_local_board_gnss:
                    lat = remote_local_board_gnss.get('longitude_deg')
                    lon = remote_local_board_gnss.get('latitude_deg')
                    sats = remote_local_board_gnss.get('sats_used', 'N/A')
                    gstat = remote_local_board_gnss.get('GNSS_status', 'N/A')
                    if lat is not None and lon is not None:
                        result += f", REMOTE Local BOARD GNSS - Lat: {lat:.6f}°\n, Lon: {lon:.6f}°\n, Sats: {sats}\n, Status: {gstat}\n"
                    else:
                        result += f", REMOTE Local BOARD GNSS - Sats: {sats}\n, Status: {gstat}\n"

                return result

            elif message_type in ['GNSSFix', 'GNSSFix2'] and decoded_data:
                return f"Lat: {decoded_data.get('latitude_deg', 'N/A'):.6f}, Lon: {decoded_data.get('longitude_deg', 'N/A'):.6f}, Alt: {decoded_data.get('altitude_m', 'N/A')}m, Sats: {decoded_data.get('sats_used', 'N/A')}"
            elif message_type == 'BatteryInfo' and decoded_data:
                status_flags = decoded_data.get('status_flags', 0)
                # Build state string
                state_parts = []
                if status_flags & 0x01: state_parts.append("In Use")
                if status_flags & 0x02: state_parts.append("Charging")
                if status_flags & 0x04: state_parts.append("Charged")
                if status_flags & 0x08: state_parts.append("Hot")
                if status_flags & 0x10: state_parts.append("Cold")
                if status_flags & 0x20: state_parts.append("Overload")
                if status_flags & 0x40: state_parts.append("Bad Battery")
                state = ", ".join(state_parts) if state_parts else "Discharging"

                voltage = decoded_data.get('voltage')
                current = decoded_data.get('current')
                

                return (f"Voltage: {f'{voltage:.5f}' if isinstance(voltage, (int, float)) else 'N/A'}V, "
                        f"Current: {f'{current:.5f}' if isinstance(current, (int, float)) else 'N/A'}A, "
                         f"Temperature: {decoded_data.get('temperature', 'N/A')}K, "
                        f"SOC: {decoded_data.get('state_of_charge_pct', 'N/A')}%, "
                        f"Status: {state}")
                                
                # return (f"Voltage: {decoded_data.get('voltage', 'N/A')}V, "
                #         f"Current: {decoded_data.get('current', 'N/A')}A, "
                #         f"Temperature: {decoded_data.get('temperature', 'N/A')}K, "
                #         f"SOC: {decoded_data.get('state_of_charge_pct', 'N/A')}%, "
                #         f"Status: {state}")

            elif message_type == 'CameraGimbalStatus' and decoded_data:
                return f"Gimbal: {decoded_data.get('gimbal_id', 'N/A')}, Mode: {decoded_data.get('mode', 'N/A')}"

            elif message_type == 'DeviceTemperature' and decoded_data:
                return f"Device ID: {decoded_data.get('device_id', 'N/A')}, Temp: {decoded_data.get('temperature', 'N/A')}K, Errors: {decoded_data.get('error_flags', 'N/A')}"

            elif message_type == 'StaticPressure' and decoded_data:
                return f"static pressure: {decoded_data.get('static_pressure', 'N/A')}, static pressure variance: {decoded_data.get('static_pressure_variance', 'N/A')}"

            elif message_type == 'RawAirData' and decoded_data:
                return f"static pressure: {decoded_data.get('static_pressure', 'N/A')}, differential pressure: {decoded_data.get('differential_pressure', 'N/A')}, static pressure sensor temperature: {decoded_data.get('static_pressure_sensor_temperature', 'N/A')}, differential pressure sensor temperature: {decoded_data.get('differential_pressure_sensor_temperature', 'N/A')}, static air temperature: {decoded_data.get('static_air_temperature', 'N/A')}, pitot temperature: {decoded_data.get('pitot_temperature', 'N/A')}"

            elif message_type == 'Sideslip' and decoded_data:
                return f"sideslip angle: {decoded_data.get('sideslip_angle', 'N/A')}, sideslip angle variance: {decoded_data.get('sideslip_angle_variance', 'N/A')}"

            elif message_type == 'Angle of Attack' and decoded_data:
                return f"angle of attack: {decoded_data.get('angle_of_attack', 'N/A')}, angle of attack variance: {decoded_data.get('angle_of_attack_variance', 'N/A')}"

            elif message_type == 'Indicated Airspeed' and decoded_data:
                return f"indicated airspeed: {decoded_data.get('indicated_airspeed', 'N/A')}, indicated airspeed variance: {decoded_data.get('indicated_airspeed_variance', 'N/A')}"

            elif message_type == 'True Airspeed' and decoded_data:
                return f"true airspeed: {decoded_data.get('true_airspeed', 'N/A')}, true airspeed variance: {decoded_data.get('true_airspeed_variance', 'N/A')}"

            elif message_type == 'RawIMU' and decoded_data:
                return f"Accel: {decoded_data.get('accelerometer', 'N/A')}, Gyro: {decoded_data.get('gyroscope', 'N/A')}"

            elif message_type == 'MagneticFieldStrength' and decoded_data:
                return f"magnetic_field: {decoded_data.get('magnetic_field', 'N/A')}"

            elif message_type == 'MagneticFieldStrength2' and decoded_data:
                return f"magnetic field 2: {decoded_data.get('magnetic_field', 'N/A')}"

            elif message_type == 'AHRS_Solution' and decoded_data:
                return f"orientation xyzw: {decoded_data.get('orientation_xyzw', 'N/A')}"

            elif message_type == 'ActuatorStatus' and decoded_data:
                return f"actuator id: {decoded_data.get('actuator_id', 'N/A')}, actuator position: {decoded_data.get('position', 'N/A')}, actuator force: {decoded_data.get('force', 'N/A')}, actuator speed: {decoded_data.get('speed', 'N/A')}"

            elif message_type == 'Panic' and decoded_data:
                return f"reason text: {decoded_data.get('reason_text', 'N/A')}, min messages: {decoded_data.get('min_messages', 'N/A')}, max_interval_ms: {decoded_data.get('max_interval_ms', 'N/A')}"

            elif decoded_data:
                return f"Data: {decoded_data}"
            else:
                return "No decoded data"
                
        except Exception as e:
            return f"Error formatting data: {str(e)}"
    
    def update_log_display(self, node_id, log_entry, message_type):
        """Update the log display with new entry"""
        # Update all nodes display
        self.all_nodes_text.config(state="normal")
        self.all_nodes_text.insert(tk.END, log_entry + "\n", message_type)
        self.all_nodes_text.see(tk.END)
        self.all_nodes_text.config(state="disabled")
        
        # Update individual node display if it exists
        node_text_attr = f"node_{node_id}_text"
        if hasattr(self, node_text_attr):
            node_text = getattr(self, node_text_attr)
            node_text.config(state="normal")
            node_text.insert(tk.END, log_entry + "\n", message_type)
            node_text.see(tk.END)
            node_text.config(state="disabled")
    
    def update_node_combo(self):
        """Update the node combo box with currently logged nodes"""
        nodes = list(self.log_files.keys())
        self.log_node_combo['values'] = nodes
        if nodes and not self.log_node_id_var.get():
            self.log_node_id_var.set(str(nodes[0]))
    
    def clear_log_display(self):
        """Clear the log display"""
        self.all_nodes_text.config(state="normal")
        self.all_nodes_text.delete(1.0, tk.END)
        self.all_nodes_text.config(state="disabled")
        
        # Clear individual node displays
        for node_id in self.log_display_data:
            node_text_attr = f"node_{node_id}_text"
            if hasattr(self, node_text_attr):
                node_text = getattr(self, node_text_attr)
                node_text.config(state="normal")
                node_text.delete(1.0, tk.END)
                node_text.config(state="disabled")
        
        self.log_display_data.clear()
    
    def close_all_logs(self):
        """Close all log files"""
        for node_id, log_file in self.log_files.items():
            try:
                log_file.close()
            except Exception as e:
                self.gui.log_message(f"Error closing log file for node {node_id}: {str(e)}")
        
        self.log_files.clear()


from PIL import Image, ImageDraw, ImageFont
import io

class EquipmentTestFrame(ttk.Frame):
    def __init__(self, parent, gui):
        super().__init__(parent)
        self.gui = gui
        self.test_results = []
        self.current_test = None
        self.test_running = False
        self.test_history = []
        self.equipment_indicators = {}
        self.circuit_msg_type = None
        self.Lora_tx_ind = False
        self.Lora_rx_ind = False
        self.Lora_tx= 0
        self.Lora_rx= 0
        self.monitoring_active = False
        self.last_messages = {}  # Store last received messages
        self.message_counts = {}  # Count messages by type
        self.lora_stats = {}  # Store LoRa statistics
        self.circuit_3720_current = 0  # Store last current value from 3720 circuit
        self.status_colors = {
            "OK": "#00FF00",      # Green
            "ACTIVE": "#0080FF",  # Blue
            "WARNING": "#FFA500",  # Orange
            "ERROR": "#FF0000",    # Red
            "CRITICAL": "#8B0000", # Dark Red
            "CLOSE": "#808080",    # Gray for closed circuit
            "NO DATA": "#D3D3D3"   # Light gray
        }
         # NEW: Add continuous transmission flags
        self.power_circuit_4830_running = False
        self.get_node_info_running = False
        self.power_circuit_thread = None
        self.get_node_info_thread = None

        self.setup_ui()

    def setup_ui(self):
        main_frame = ttk.LabelFrame(self, text="Equipment TEST", padding="10")
        main_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        controls_frame = ttk.LabelFrame(main_frame, text="Testing Controls", padding="10")
        controls_frame.pack(fill="x", pady=(0, 10))
        
        controls_grid = ttk.Frame(controls_frame)
        controls_grid.pack(fill="x", padx=5, pady=5)
        
        # Monitoring controls only
        self.start_monitor_btn = ttk.Button(controls_grid, text="Start Testing", command=self.start_monitoring)
        self.start_monitor_btn.grid(row=0, column=0, padx=5, pady=5, sticky="w")
        
        self.stop_monitor_btn = ttk.Button(controls_grid, text="Stop Testing", command=self.stop_monitoring, state="disabled")
        self.stop_monitor_btn.grid(row=0, column=1, padx=5, pady=5, sticky="w")
        
        ttk.Button(controls_grid, text="Clear Results", command=self.clear_results).grid(row=0, column=2, padx=5, pady=5, sticky="w")
        
        ttk.Button(controls_grid, text="Export Log", command=self.export_log).grid(row=0, column=3, padx=5, pady=5, sticky="w")
        
        self.monitor_status_var = tk.StringVar(value="Testing Stopped")
        status_label = ttk.Label(controls_grid, textvariable=self.monitor_status_var, font=('Arial', 9))
        status_label.grid(row=0, column=4, padx=20, sticky="w", pady=5)
         # NEW: Continuous Transmission Controls
        continuous_frame = ttk.LabelFrame(main_frame, text="Continuous Transmission", padding="10")
        continuous_frame.pack(fill="x", pady=(0, 10))
        
        continuous_grid = ttk.Frame(continuous_frame)
        continuous_grid.pack(fill="x", padx=5, pady=5)
        
        # Power Circuit 4830 controls
        ttk.Label(continuous_grid, text="Charging Power Circuit :", font=('Arial', 9, 'bold')).grid(row=0, column=0, sticky="w", pady=2)
        
        self.power_circuit_btn = ttk.Button(continuous_grid, text="Start", 
                                          command=self.start_power_circuit_4830)
        self.power_circuit_btn.grid(row=0, column=1, padx=5, pady=2, sticky="w")
        
        self.stop_power_circuit_btn = ttk.Button(continuous_grid, text="Stop", 
                                               command=self.stop_power_circuit_4830, state="disabled")
        self.stop_power_circuit_btn.grid(row=0, column=2, padx=5, pady=2, sticky="w")
        
    
        # Status indicators for continuous transmission
        self.power_circuit_status_var = tk.StringVar(value="Stopped")
        ttk.Label(continuous_grid, textvariable=self.power_circuit_status_var, 
                 font=('Arial', 9)).grid(row=0, column=3, padx=20, sticky="w", pady=2)
        
      
        # Results display
        results_frame = ttk.LabelFrame(main_frame, text="Equipment Status", padding="10")
        results_frame.pack(fill="both", expand=True)
        
        self.results_notebook = ttk.Notebook(results_frame)
        self.results_notebook.pack(fill="both", expand=True)
        
        # Equipment Status Tab
        self.equipment_frame = ttk.Frame(self.results_notebook)
        self.results_notebook.add(self.equipment_frame, text="Equipment Status")
        
        self.equipment_container = ttk.Frame(self.equipment_frame)
        self.equipment_container.pack(fill="both", expand=True, padx=5, pady=5)
        
        self.equipment_canvas = tk.Canvas(self.equipment_container, highlightthickness=0)
        self.equipment_scrollbar = ttk.Scrollbar(self.equipment_container, orient="vertical", command=self.equipment_canvas.yview)
        self.equipment_scrollable_frame = ttk.Frame(self.equipment_canvas)
        
        self.equipment_scrollable_frame.bind(
            "<Configure>",
            lambda e: self.equipment_canvas.configure(scrollregion=self.equipment_canvas.bbox("all"))
        )
        
        self.equipment_canvas.create_window((0, 0), window=self.equipment_scrollable_frame, anchor="nw")
        self.equipment_canvas.configure(yscrollcommand=self.equipment_scrollbar.set)
        
        self.equipment_canvas.pack(side="left", fill="both", expand=True)
        self.equipment_scrollbar.pack(side="right", fill="y")
        
        self.equipment_grid = ttk.Frame(self.equipment_scrollable_frame)
        self.equipment_grid.pack(fill="both", expand=True, padx=10, pady=10)
        self.initialize_equipment_indicators()
        
        # Message History Tab
        self.history_frame = ttk.Frame(self.results_notebook)
        self.results_notebook.add(self.history_frame, text="Message History")
        
        history_columns = ("Timestamp", "Message Type", "Node ID", "Status", "Details")
        self.history_tree = ttk.Treeview(self.history_frame, columns=history_columns, show="headings", height=15)
        
        for col in history_columns:
            self.history_tree.heading(col, text=col)
            if col == "Timestamp":
                self.history_tree.column(col, width=120)
            elif col == "Message Type":
                self.history_tree.column(col, width=150)
            elif col == "Node ID":
                self.history_tree.column(col, width=80)
            elif col == "Status":
                self.history_tree.column(col, width=100)
            else:
                self.history_tree.column(col, width=200)
        
        history_scrollbar = ttk.Scrollbar(self.history_frame, orient="vertical", command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=history_scrollbar.set)
        
        self.history_tree.pack(side="left", fill="both", expand=True)
        history_scrollbar.pack(side="right", fill="y")
        self.history_tree.bind("<Double-1>", self.on_history_item_double_click)
    
    def start_power_circuit_4830(self):
        """Start continuous transmission of Power Circuit Status 4830"""
        if self.power_circuit_4830_running:
            return
            
        port = self.gui.get_selected_port()
        if not port or port not in self.gui.comm_modules:
            messagebox.showerror("Error", "No valid communication port available")
            return
            
        interval = 1000
          
        self.power_circuit_4830_running = True
        self.power_circuit_btn.config(state="disabled")
        self.stop_power_circuit_btn.config(state="normal")
        self.power_circuit_status_var.set("Running...")
        
        # Start transmission in a separate thread
        self.power_circuit_thread = threading.Thread(
            target=self._power_circuit_4830_worker, 
            args=(port, interval), 
            daemon=True
        )
        self.power_circuit_thread.start()
        
        self.gui.log_message(f"Started continuous Power Circuit 4830 transmission on {port} (interval: {interval}ms)")

    def stop_power_circuit_4830(self):
        """Stop continuous transmission of Power Circuit Status 4830"""
        self.power_circuit_4830_running = False
        self.power_circuit_btn.config(state="normal")
        self.stop_power_circuit_btn.config(state="disabled")
        self.power_circuit_status_var.set("Stopped")
        self.gui.log_message("Stopped continuous Power Circuit 4830 transmission")

    def _power_circuit_4830_worker(self, port, interval):
        """Worker thread for continuous Power Circuit 4830 transmission"""
        try:
            comm_module = self.gui.comm_modules[port]
            count = 0
            
            while self.power_circuit_4830_running:
                # Send Power Circuit Status with circuit ID 4830
                success = comm_module.broadcast_power_circuit_status(
                    circuit_id=4830,
                    voltage=12.6,  # Example values - you can make these configurable
                    current=0.5
                )
                
                if success:
                    count += 1
                    # Update status every 10 transmissions to reduce GUI updates
                    if count % 10 == 0:
                        self.gui.root.after(0, lambda: self.power_circuit_status_var.set(f"Sent: {count}"))
                
                # Wait for the specified interval
                time.sleep(interval / 1000.0)
                
        except Exception as e:
            error_msg = f"Power Circuit 4830 transmission error: {str(e)}"
            self.gui.log_message(error_msg)
            self.gui.root.after(0, lambda: self.power_circuit_status_var.set(f"Error: {str(e)}"))
        finally:
            self.gui.root.after(0, self.stop_power_circuit_4830)

    # NEW: GetNodeInfo methods
    def start_get_node_info(self):
        """Start continuous transmission of GetNodeInfo requests"""
        if self.get_node_info_running:
            return
            
        port = self.gui.get_selected_port()
        if not port or port not in self.gui.comm_modules:
            messagebox.showerror("Error", "No valid communication port available")
            return
            
        try:
            interval = 1000
            target_node =24
            if interval < 500:  # GetNodeInfo might be heavier, so longer minimum interval
                messagebox.showwarning("Warning", "Interval too short. Minimum 500ms recommended for GetNodeInfo.")
                return
            if not (1 <= target_node <= 127):
                raise ValueError("Node ID must be between 1 and 127")
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid value: {str(e)}")
            return
            
        self.get_node_info_running = True
         
        # Start transmission in a separate thread
        self.get_node_info_thread = threading.Thread(
            target=self._get_node_info_worker, 
            args=(port, target_node, interval), 
            daemon=True
        )
        self.get_node_info_thread.start()
        
        self.gui.log_message(f"Started continuous GetNodeInfo requests to node {target_node} on {port} (interval: {interval}ms)")

    def stop_get_node_info(self):
        """Stop continuous transmission of GetNodeInfo requests"""
        self.get_node_info_running = False
        self.gui.log_message("Stopped continuous GetNodeInfo requests")

    def _get_node_info_worker(self, port, target_node, interval):
        """Worker thread for continuous GetNodeInfo requests"""
        try:
            comm_module = self.gui.comm_modules[port]
            count = 0
            
            while self.get_node_info_running:
                # Send GetNodeInfo request
                success = comm_module.send_get_node_info_request(target_node)
                
                if success:
                    count += 1
                   
                # Wait for the specified interval
                time.sleep(interval / 1000.0)
                
        except Exception as e:
            error_msg = f"GetNodeInfo transmission error: {str(e)}"
            self.gui.log_message(error_msg)
            # self.gui.root.after(0, lambda: self.get_node_info_status_var.set(f"Error: {str(e)}"))
        finally:
            self.gui.root.after(0, self.stop_get_node_info)
        
        # # Statistics Tab
        # self.stats_frame = ttk.Frame(self.results_notebook)
        # self.results_notebook.add(self.stats_frame, text="Statistics")
        # self.setup_statistics_view()
        
        # # LoRa Statistics Tab
        # self.lora_frame = ttk.Frame(self.results_notebook)
        # self.results_notebook.add(self.lora_frame, text="LoRa Statistics")
        # self.setup_lora_statistics_view()

    def initialize_equipment_indicators(self):
        """Initialize equipment status indicators based on documentation"""
        equipment_types = [
            {"name": "GNSS Receiver", "types": ["GNSS Fix", "GNSS Fix2"], "icon": "🛰️", "doc_ref": "3.4.1, 3.4.2"},
            {"name": "Battery System", "types": ["Battery Info"], "icon": "🔋", "doc_ref": "3.3.2"},
            {"name": "Temperature Sensor", "types": ["Device Temperature"], "icon": "🌡️", "doc_ref": "3.3.3"},
            {"name": "Power Circuit 7.4V", "types": ["Power Circuit Status 7420"], "icon": "⚡", "doc_ref": "3.3.1"},
            {"name": "Power Circuit 3.7V", "types": ["Power Circuit Status 3720"], "icon": "🔋", "doc_ref": "3.3.1"},
            {"name": "Power Circuit 3.3V", "types": ["Power Circuit Status 3320"], "icon": "⚡", "doc_ref": "3.3.1"},
            {"name": "Charging Power", "types": ["Power Circuit Status 4830"], "icon": "🔌", "doc_ref": "3.4.3"},
            {"name": "Beacon Status", "types": ["Status"], "icon": "🗼", "doc_ref": "3.7.3"},
            {"name": "Node Status", "types": ["Node Status"], "icon": "🖥️", "doc_ref": "3.2.2"},
            {"name": "Node Info", "types": ["GetNodeInfo"], "icon": "ℹ️", "doc_ref": "3.2.1"},
            # {"name": "CAN Transport", "types": ["GetTransportStats"], "icon": "🔗", "doc_ref": "3.2.3"},
            {"name": "LoRa TX", "types": ["indtx"], "icon": "📤", "doc_ref": "3.7.1"},
            {"name": "LoRa RX", "types": ["indrx"], "icon": "📥", "doc_ref": "3.7.1"},
        ]

        for i, equipment in enumerate(equipment_types):
            row = i // 6  # 4 columns per row
            col = i % 6
            self.create_equipment_indicator(equipment, row, col)

    def create_equipment_indicator(self, equipment, row, col):
        """Create an equipment status indicator"""
        equipment_frame = ttk.LabelFrame(self.equipment_grid, text=equipment["name"], padding="10")
        equipment_frame.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        
        self.equipment_grid.columnconfigure(col, weight=1)
        self.equipment_grid.rowconfigure(row, weight=1)
        
        # Status indicator
        indicator_frame = ttk.Frame(equipment_frame)
        indicator_frame.pack(fill="x", pady=(0, 10))
        
        indicator_canvas = tk.Canvas(indicator_frame, width=100, height=100, highlightthickness=0)
        indicator_canvas.pack()
        
        # Create colored circle indicator
        indicator_id = indicator_canvas.create_oval(10, 10, 90, 90, fill="gray", outline="black", width=2)
        
        # Icon
        icon_id = indicator_canvas.create_text(50, 35, text=equipment["icon"], font=('Arial', 20))
        
        # Status text
        status_text_id = indicator_canvas.create_text(50, 75, text="NO DATA", font=('Arial', 10, 'bold'))
        
        # Information frame
        info_frame = ttk.Frame(equipment_frame)
        info_frame.pack(fill="x")
        
        # Document reference
        doc_frame = ttk.Frame(info_frame)
        doc_frame.pack(fill="x", pady=2)
        ttk.Label(doc_frame, text="Doc Ref:", font=('Arial', 8, 'bold')).pack(side="left")
        ttk.Label(doc_frame, text=equipment["doc_ref"], font=('Arial', 8)).pack(side="left", padx=(5, 0))
        
        # Last update
        last_update_frame = ttk.Frame(info_frame)
        last_update_frame.pack(fill="x", pady=2)
        ttk.Label(last_update_frame, text="Last Update:", font=('Arial', 8, 'bold')).pack(side="left")
        last_update_label = ttk.Label(last_update_frame, text="Never", font=('Arial', 8))
        last_update_label.pack(side="left", padx=(5, 0))
        
        # Message count
        count_frame = ttk.Frame(info_frame)
        count_frame.pack(fill="x", pady=2)
        ttk.Label(count_frame, text="Messages:", font=('Arial', 8, 'bold')).pack(side="left")
        count_label = ttk.Label(count_frame, text="0", font=('Arial', 8))
        count_label.pack(side="left", padx=(5, 0))
        
        # Details button
        details_btn = ttk.Button(equipment_frame, text="View Details",
                               command=lambda: self.show_equipment_details(equipment["name"]))
        details_btn.pack(pady=(5, 0))
        
        # Store indicator data
        self.equipment_indicators[equipment["name"]] = {
            'frame': equipment_frame,
            'indicator_canvas': indicator_canvas,
            'indicator_id': indicator_id,
            'icon_id': icon_id,
            'status_text_id': status_text_id,
            'last_update_label': last_update_label,
            'count_label': count_label,
            'types': equipment["types"],
            'doc_ref': equipment["doc_ref"],
            'last_update_time': None,
            'last_status': "NO DATA",
            'last_details': None,
            'message_count': 0
        }

    def start_monitoring(self):
        """Start monitoring received messages"""
        port = self.gui.get_selected_port()
        if not port or port not in self.gui.comm_modules:
            messagebox.showerror("Error", "No valid communication port available")
            return
            
        self.monitoring_active = True
        self.start_monitor_btn.config(state="disabled")
        self.stop_monitor_btn.config(state="normal")
        self.monitor_status_var.set("Monitoring Active - Receiving Messages...")
        self.start_get_node_info()
        # Start monitoring in a separate thread
        threading.Thread(target=self._monitor_messages, args=(port,), daemon=True).start()

    def stop_monitoring(self):
        """Stop monitoring"""
        self.monitoring_active = False
        self.start_monitor_btn.config(state="normal")
        self.stop_monitor_btn.config(state="disabled")
        self.monitor_status_var.set("Monitoring Stopped")
        self.stop_get_node_info()

    def _monitor_messages(self, port):
        """Monitor and process incoming messages"""
        try:
            comm_module = self.gui.comm_modules[port]
            
            while self.monitoring_active:
                # Get received messages
                messages = comm_module.get_received_messages()
                
                for message in messages:
                    if not self.monitoring_active:
                        break
                        
                    # Process the message
                    self._process_received_message(message)
                
                # Small delay to prevent excessive CPU usage
                time.sleep(0.1)
                
        except Exception as e:
            error_msg = str(e)
            self.gui.log_message(f"Monitoring error: {error_msg}")
            self.gui.root.after(0, lambda: self.monitor_status_var.set(f"Monitoring error: {error_msg}"))
        finally:
            self.gui.root.after(0, lambda: self.stop_monitoring())

    def _process_received_message(self, message):
        """Process a received message and update indicators"""
        try:
            if not isinstance(message, dict):
                return
                
            source_node = message.get('source_node_id')
            data_type_id = message.get('data_type_id')
            decoded_data = message.get('decoded_data', {})
            
            # Map data type ID to message type
            msg_type_map = {
                1060: "GNSS Fix", 
                1061: "GNSS Fix2",
                1092: "Battery Info",
                1110: "Device Temperature",
                1091: "Power Circuit Status",
                1663: "Status", 
                341: "Node Status", 
                1: "GetNodeInfo",
                23: "GetTransportStats"
            }
            
            circuit_id_map = {
                7420: "Power Circuit Status 7420",
                3720: "Power Circuit Status 3720",
                3320: "Power Circuit Status 3320",
                4830: "Power Circuit Status 4830",
            }
            
            message_type = msg_type_map.get(data_type_id, "Unknown")
            
            # Handle power circuit status specifically
            if message_type == "Power Circuit Status":
                circuit_id = decoded_data.get('circuit_id')
                message_type = circuit_id_map.get(circuit_id, "Power Circuit Status")
            
            # Extract status based on message content
            status, details = self._analyze_message_status(message_type, decoded_data)
            
            # Update equipment indicator
            self._update_equipment_status(message_type, status, details)
            
            # # Handle LoRa statistics from Status message
            # if message_type == "Status" and decoded_data:
            #     self._process_lora_statistics(decoded_data, source_node)
            
            # Add to history
            timestamp = time.strftime("%H:%M:%S")
            self.gui.root.after(0, lambda: self.history_tree.insert("", 0, values=(
                timestamp, message_type, source_node, status, details
            )))
            
            # Log the message
            self.gui.log_message(f"Received: {message_type} from Node {source_node} - {status}")
            
        except Exception as e:
            self.gui.log_message(f"Error processing message: {str(e)}")

  
    def _update_lora_tx_indicator(self):
        """Update the LoRa TX indicator based on the Lora_tx_ind flag"""
        if "LoRa TX" in self.equipment_indicators:
            indicator = self.equipment_indicators["LoRa TX"]
            
            if self.Lora_tx_ind:
                status_text = "ACTIVE"
                color = self.status_colors["ACTIVE"]
                details = "LoRa transmission active"
            else:
                status_text = "INACTIVE"
                color = self.status_colors["WARNING"]
                details = "No LoRa transmission detected"
            
            # Update the indicator
            indicator['indicator_canvas'].itemconfig(indicator['indicator_id'], fill=color)
            indicator['indicator_canvas'].itemconfig(indicator['status_text_id'], text=status_text)
            # Force canvas update to ensure changes are visible
            indicator['indicator_canvas'].update_idletasks()
            # Update last update time
            current_time = time.time()
            indicator['last_update_time'] = current_time
            last_update_str = time.strftime("%H:%M:%S", time.localtime(current_time))
            indicator['last_update_label'].config(text=last_update_str)
            
            # Update message count
            indicator['message_count'] += 1
            indicator['count_label'].config(text=str(indicator['message_count']))
            
            # Store last status and details
            indicator['last_status'] = status_text
            indicator['last_details'] = details

    def _update_lora_rx_indicator(self):
        """Update the LoRa RX indicator based on the Lora_rx_ind flag"""
        if "LoRa RX" in self.equipment_indicators:
            indicator = self.equipment_indicators["LoRa RX"]
            
            if self.Lora_rx_ind:
                status_text = "ACTIVE"
                color = self.status_colors["ACTIVE"]
                details = "LoRa reception active"
            else:
                status_text = "INACTIVE"
                color = self.status_colors["WARNING"]
                details = "No LoRa reception detected"
            
            # Update the indicator
            indicator['indicator_canvas'].itemconfig(indicator['indicator_id'], fill=color)
            indicator['indicator_canvas'].itemconfig(indicator['status_text_id'], text=status_text)
            
            # Update last update time
            current_time = time.time()
            indicator['last_update_time'] = current_time
            last_update_str = time.strftime("%H:%M:%S", time.localtime(current_time))
            indicator['last_update_label'].config(text=last_update_str)
            
            # Update message count
            indicator['message_count'] += 1
            indicator['count_label'].config(text=str(indicator['message_count']))
            
            # Store last status and details
            indicator['last_status'] = status_text
            indicator['last_details'] = details

    def _analyze_message_status(self, message_type, decoded_data):
        """Analyze message content and determine status"""
        try:
            if not decoded_data:
                return "NO DATA", "No data received"
            
            if message_type in ["GNSS Fix", "GNSS Fix2"]:
                status = decoded_data.get('status', 0)
                sats_used = decoded_data.get('sats_used', 0)
                if 'latitude' in decoded_data: latitude=decoded_data.get('latitude', 0) 
                if 'longitude' in decoded_data: longitude=decoded_data.get('longitude', 0) 
                if 'altitude' in decoded_data: altitude=decoded_data.get('altitude', 0) 
                if status >= 2:  # 2D or 3D fix
                    status_text = "OK"
                    details = f"Fix: {['NO_FIX', 'TIME_ONLY', '2D_FIX', '3D_FIX'][status]}, Sats: {sats_used}"
                    details+=f"Lat: {latitude:.6f} , Lon: {longitude:.6f} ,Alt: {altitude:.6f}"
                else:
                    status_text = "WARNING"
                    details = f"Fix: {['NO_FIX', 'TIME_ONLY', '2D_FIX', '3D_FIX'][status]}, Sats: {sats_used}"
                
                return status_text, details
                    
            elif message_type == "Battery Info":
                voltage = decoded_data.get('voltage', 0)
                current = decoded_data.get('current', 0)
                temperature= decoded_data.get('temperature', 0)-273.15
                state_of_charge = decoded_data.get('state_of_charge_pct', 0)
                status_flags = decoded_data.get('status_flags', 0)
                self.Status_Flags=status_flags
                # Build state string
                state_parts = []
                if status_flags & 0x01: state_parts.append("In Use")
                if status_flags & 0x02: state_parts.append("Charging")
                if status_flags & 0x04: state_parts.append("Charged")
                if status_flags & 0x08: state_parts.append("Hot")
                if status_flags & 0x10: state_parts.append("Cold")
                if status_flags & 0x20: state_parts.append("Overload")
                if status_flags & 0x40: state_parts.append("Bad Battery")
                state = ", ".join(state_parts) if state_parts else "Discharging"

                if 3.0 <= voltage <= 4.2:  # Normal Li-ion range
                    status_text = "OK"
                elif (status_flags & 0x02)==0 and voltage<2.5:
                      status_text = "ERROR" 
                else:
                    status_text = "WARNING"
                
                charging = "Charging" if current > 0 else "Discharging"
                details = f"Voltage: {voltage:.2f}V,  Current: {current:.3f}A ,  temperature :  {temperature:.3f}°C ,state_of_charge:{state_of_charge}%, {charging} , Status: {state}"
                
                return status_text, details
                    
            elif message_type == "Device Temperature":
                temp_k = decoded_data.get('temperature', 0)
                temp_c = temp_k - 273.15
                
                if -39<= temp_c <= 85:  # Normal operating range
                    status_text = "OK"
                # elif -20 <= temp_c <= 100:  # Extended range
                #     status_text = "WARNING"
                elif temp_c > 85 :
                    status_text = "ERROR"
                    details += " [OVERHEATING] "
                elif temp_c < -39 : 
                    status_text = "ERROR"
                    details += " [OVERCOLLING] "
            
                details = f"Temp: {temp_c:.1f}°C"
                
                return status_text, details
                    
            elif "Power Circuit Status" in message_type:
                voltage = decoded_data.get('voltage', 0)
                current = decoded_data.get('current', 0)
                error_flags = decoded_data.get('error_flags', 0)
                
                status_text = "UNKNOWN"
                details = f"Voltage: {voltage:.2f}V, Current: {current:.3f}A"

                # --- 3.7V Battery Circuit (ID 3720) ---
                if message_type == "Power Circuit Status 3720":
                    # Store the current value for use with 4830 circuit (charging status)
                    self.circuit_3720_current = current
                    self.circuit_3720_voltage=voltage
                    # Custom status based on current flow
                    if current > 0.1:  # Charging
                        status_text = "CHARGING"
                        details = f"Battery Charging. V: {voltage:.2f}V, I: {current:.3f}A"
                    elif current < -0.1: # Discharging
                        status_text = "DISCHARGING"
                        details = f"Battery Discharging. V: {voltage:.2f}V, I: {current:.3f}A"
                    elif abs(current) > 0.3:
                        status_text = "ERROR"
                        details += " [OVERCURRENT]  "
                    if voltage > 4.2:
                        status_text = "ERROR"
                        details += " [OVERVOLTAGE] "
                    elif  voltage < 2.7 :
                        status_text = "ERROR"
                        details += " [UNDERVOLTAGE] "
                    else: # Idle
                        status_text = "OK"
                        details = f"Battery Idle. V: {voltage:.2f}V, I: {current:.3f}A"
                 
                    self._update_4830_circuit_status()
                # --- 7.4V Main Power Circuit (ID 7420) ---
                elif message_type == "Power Circuit Status 7420":
                    if voltage > 8.0:
                        status_text = "ERROR"
                        details += " [OVERVOLTAGE]"
                    elif voltage < 7.0:
                        status_text = "ERROR"
                        details += " [UNDERVOLTAGE]"
                    elif current > 0.4:
                        status_text = "ERROR"
                        details += " [OVERCURRENT]"
                    elif current < 0.005:
                        status_text = "WARNING" # Or ERROR, depending on desired strictness
                        details += " [UNDERCURRENT]"
                    else:
                        status_text = "OK"
                     
                # --- 3.3V Internal Power Circuit (ID 3320) ---
                elif message_type == "Power Circuit Status 3320":
                    details = f"Voltage: {voltage:.2f}V" # Current is not measured
                    if voltage > 3.6:
                        status_text = "ERROR"
                        details += " [OVERVOLTAGE]"
                    elif voltage < 3.0:
                        status_text = "ERROR"
                        details += " [UNDERVOLTAGE]"
                    else:
                        status_text = "OK"
                # Other power circuits (7.4V, 3.3V, 4.83V)
                else:
                    if error_flags == 0:
                        status_text = "OK"
                    else:
                        status_text = "WARNING"
                    
                    details = f"Voltage: {voltage:.2f}V, Current: {current:.2f}A"
                    if error_flags != 0:
                        details += f", Errors: 0x{error_flags:02X}"
                    
                return status_text, details
                    
            elif message_type == "Status":
                bmode = decoded_data.get('Bmode', 0)
                mode_names = ["Power_off", "Standby", "Beacon", "Locator"]
                mode_name = mode_names[bmode] if bmode < len(mode_names) else f"Unknown({bmode})"
                
                # Check Tx and Rx link info
                tx_info = decoded_data.get('TxLinkInfo', 0)
                rx_info = decoded_data.get('RxLinkInfo', 0)
                if tx_info == 1:  # Power error
                    status_text = "ERROR"
                elif rx_info == 0:  # No sync
                    status_text = "WARNING"
                else:
                    status_text = "ACTIVE"
                    
                tx_status = ["OK", "PowerErr"][tx_info] if tx_info < 2 else f"Tx:{tx_info}"
                rx_status = ["NoSync", "FailSync", "Sync"][rx_info] if rx_info < 3 else f"Rx:{rx_info}"
                
                details = f"Mode: {mode_name}, Tx: {tx_status}, Rx: {rx_status}"
                if 'LocalGnssInfo' in decoded_data:
                    self._update_gnss_indicator_from_status(decoded_data['LocalGnssInfo'], "Local")
                    gnss = decoded_data['LocalGnssInfo']
                if 'latitude_deg' in gnss and 'longitude_deg' in gnss:
                    lat = gnss['latitude_deg'] / 1e8
                    lon = gnss['longitude_deg'] / 1e8
                    details+=f"Local Gnss Info\n"
                    details+=f"lat : {lat:.4f}\n"
                    details+=f"log : {lon:.4f}\n"
                if 'sats_used' in gnss:
                    details+=f"Local Sats: {gnss['sats_used']}\n"
                if 'GNSS_status' in gnss:
                    status_map = {0: "NO_FIX", 1: "TIME_ONLY", 2: "2D_FIX", 3: "3D_FIX"}
                    status_str = status_map.get(gnss['GNSS_status'], f"Status:{gnss['GNSS_status']}")
                    details+=f"Local GNSS: {status_str}\n"
                 # Local Board GNSS Information
                if 'LocalBoardGnssInfo' in decoded_data:
                    gnss = decoded_data['LocalBoardGnssInfo']
                    if 'latitude_deg' in gnss and 'longitude_deg' in gnss:
                        lat = gnss['latitude_deg'] / 1e8
                        lon = gnss['longitude_deg'] / 1e8
                        details+=f"Local Board GnssInfo \n"
                        details+=f"lat : {lat:.4f}\n"
                        details+=f"lon:  {lon:.4f}\n"
                    if 'sats_used' in gnss:
                        details+=f"Board Sats: {gnss['sats_used']}\n"
                    if 'GNSS_status' in gnss:
                        status_map = {0: "NO_FIX", 1: "TIME_ONLY", 2: "2D_FIX", 3: "3D_FIX"}
                        status_str = status_map.get(gnss['GNSS_status'], f"Status:{gnss['GNSS_status']}")
                        details+=f"Board GNSS: {status_str}\n"
                    # Local LoRa Information
                if 'LocalLoraInfo' in decoded_data:
                    lora = decoded_data['LocalLoraInfo']
                    details+=f"Local Lora Info\n"
                    if 'RSSI' in lora:
                        details+=f"Local RSSI: {lora['RSSI']}dBm\n"
                    if 'SNR' in lora:
                        details+="Local SNR: {lora['SNR']}dB\n"
                    if 'frames_tx' in lora:
                        details+=f"Local Tx: {lora['frames_tx']}\n"
                        self.Lora_tx_ind=False
                        # if lora['frames_tx']>0:
                        #     self.Lora_tx_ind=True
                        self.Lora_tx_ind=lora['frames_tx']>0 and self.Lora_tx != lora['frames_tx']
                        self._update_lora_tx_indicator()
                        self.Lora_tx = lora['frames_tx']
                    if 'frames_rx' in lora:
                        details+=f"Local Rx: {lora['frames_rx']}\n"
                        self.Lora_rx_ind=False
                        # if lora['frames_rx']>0:
                        #     self.Lora_rx_ind=True
                        self.Lora_rx_ind=lora['frames_rx']>0 and self.Lora_rx != lora['frames_rx']
                        self._update_lora_rx_indicator()
                        self.Lora_rx = lora['frames_rx']
                    # Remote GNSS Information
                if 'RemoteGnssInfo' in decoded_data:
                    gnss = decoded_data['RemoteGnssInfo']
                    if 'latitude_deg' in gnss and 'longitude_deg' in gnss:
                        lat = gnss['latitude_deg'] / 1e8
                        lon = gnss['longitude_deg'] / 1e8
                        details+f"Remote Gnss Info\n"
                        details+=f"lat: {lat:.4f}\n"
                        details+=f"{lon:.4f}\n"
                    if 'sats_used' in gnss:
                        details+=f"Remote Sats: {gnss['sats_used']}\n"
                    if 'GNSS_status' in gnss:
                        status_map = {0: "NO_FIX", 1: "TIME_ONLY", 2: "2D_FIX", 3: "3D_FIX"}
                        status_str = status_map.get(gnss['GNSS_status'], f"Status:{gnss['GNSS_status']}")
                        details+=f"Remote GNSS: {status_str}\n"
                # Remote Board GNSS Information
                if 'RemoteBoardGnssInfo' in decoded_data:
                    gnss = decoded_data['RemoteBoardGnssInfo']
                    if 'latitude_deg' in gnss and 'longitude_deg' in gnss:
                        lat = gnss['latitude_deg'] / 1e8
                        lon = gnss['longitude_deg'] / 1e8
                        details+=f"Remote Board Gnss Info\n"
                        details+=f"lat: {lat:.4f}\n"
                        details+=f"lon: {lon:.4f}\n"
                    if 'sats_used' in gnss:
                        details+=f"Remote Board Sats: {gnss['sats_used']}\n"
                    if 'GNSS_status' in gnss:
                        status_map = {0: "NO_FIX", 1: "TIME_ONLY", 2: "2D_FIX", 3: "3D_FIX"}
                        status_str = status_map.get(gnss['GNSS_status'], f"Status:{gnss['GNSS_status']}")
                        details+=f"Remote Board GNSS: {status_str}\n"
                # Remote LoRa Information
                if 'RemoteLoraInfo' in decoded_data:
                    lora = decoded_data['RemoteLoraInfo']
                    details+=f"Remote Lora Info\n"
                    if 'RSSI' in lora:
                        details+=f"Remote RSSI: {lora['RSSI']}dBm\n"
                    if 'SNR' in lora:
                        details+=f"Remote SNR: {lora['SNR']}dB\n"
                    if 'frames_tx' in lora:
                        details+=f"Remote Tx: {lora['frames_tx']}\n"
                    if 'frames_rx' in lora:
                        details+=f"Remote Rx: {lora['frames_rx']}\n"
            
                return status_text, details
                
            elif message_type == "Node Status":
                health = decoded_data.get('health', 0)
                vendor_status = decoded_data.get('vendor_specific_status_code', 0)
                
                health_names = ["OK", "WARNING", "ERROR", "CRITICAL"]
                health_name = health_names[health] if health < len(health_names) else f"Unknown({health})"
                
                status_text = health_name
                
                # Decode vendor status bits
                errors = []
                if vendor_status & (1 << 0): errors.append("Input Power Controller")
                if vendor_status & (1 << 1): errors.append("Battery Power Controller")
                if vendor_status & (1 << 2): errors.append("GNSS Receiver")
                if vendor_status & (1 << 3): errors.append("Lora Transceiver")
                if vendor_status & (1 << 4): errors.append("Temperature Sensor")
                if vendor_status & (1 << 5): errors.append("Overvoltage")
                if vendor_status & (1 << 6): errors.append("Undervoltage")
                if vendor_status & (1 << 7): errors.append("Overcurrent")
                if vendor_status & (1 << 8): errors.append("Undercurrent")
                if vendor_status & (1 << 9): errors.append("Electronics Overvoltage")
                if vendor_status & (1 << 10): errors.append("Electronics Undervoltage")
                if vendor_status & (1 << 11): errors.append("Temperature Out of Range")
                if vendor_status & (1 << 12): errors.append("Charge Current High")
                if vendor_status & (1 << 13): errors.append("Battery Voltage Low")
                if vendor_status & (1 << 14): errors.append("Overvoltage charging voltage")
                if vendor_status & (1 << 15): errors.append("Undervoltage charging voltage")


                details = f"Uptime: {decoded_data.get('uptime_sec', 'N/A')}s, "
                details += f"Health: {decoded_data.get('health', 'N/A')}, "
                details += f"Mode: {decoded_data.get('mode', 'N/A')}, "
                details += f"Sub-mode: {decoded_data.get('sub_mode', 'N/A')}, "
                 # Safely convert Vendor Code to Hexadecimal
                v_code = decoded_data.get('vendor_specific_status_code')
                # If it's an integer, format as 0x00. Otherwise, show 'N/A'
                v_code_hex = f"0x{v_code:02X}" if isinstance(v_code, int) else 'N/A'
                details += f"Vendor Code: {v_code_hex}\n"
                
                # details = f"Health: {health_name}"
                if errors:
                    details += f", Errors: {', '.join(errors[:3])}"  # Show first 3 errors
                    if len(errors) > 3:
                        details += f" (+{len(errors)-3} more)"
                
                return status_text, details
                
            elif message_type == "GetNodeInfo":
                # # Node name
                name = decoded_data['name']
                if isinstance(name, (list, tuple)):
                    name = ''.join(chr(b) for b in name if b != 0)
                details=f"Name: {name}\n"
                details+=f"SW: {decoded_data['software_version']}\n"
                details+=f"HW: {decoded_data['hardware_version']}\n"
    
                status_text= "ACTIVE"
                return status_text, details
                
            elif message_type == "GetTransportStats":
                transfers_tx = decoded_data.get('transfers_tx', 0)
                transfers_rx = decoded_data.get('transfers_rx', 0)
                transfers_errors = decoded_data.get('transfers_errors', 0)
                
                if transfers_errors > 0:
                    status_text = "WARNING"
                else:
                    status_text = "ACTIVE"
                
                details = f"TX: {transfers_tx}, RX: {transfers_rx}, Errors: {transfers_errors}"
                
                return status_text, details
                
            else:
                return "ACTIVE", "Message received"
                
        except Exception as e:
            return "ERROR", f"Analysis error: {str(e)}"

    
    
    def _update_4830_circuit_status(self):
        """Update the 4830 circuit status based on 20 current value"""
        try:
            # Get the 4830 circuit indicator
            if "Charging Power" in self.equipment_indicators:
                indicator = self.equipment_indicators["Charging Power"]
                state_charge= 1 if self.Status_Flags & 0x02 else 0

                
                # Determine status based on 3720 current
                if  state_charge==1 and  self.circuit_3720_voltage > 2.7 :
                    status_text = "OK"
                    details = f"Charging Active (3720 Voltage: {self.circuit_3720_voltage:.2f}V  3720 Current: {self.circuit_3720_current:.2f}A )"
                    color = self.status_colors["OK"]
                elif state_charge==1 and  self.circuit_3720_voltage < 2.7 :
                    status_text = "ERROR"
                    details = f"Charging circuit error (3720 Voltage: {self.circuit_3720_voltage:.2f}V  3720 Current: {self.circuit_3720_current:.2f}A )"
                    color = self.status_colors["ERROR"]

                elif state_charge==0:
                    status_text = "CLOSE"
                    details = f"Not Charging (3720 Voltage: {self.circuit_3720_voltage:.2f}V 3720 Current: {self.circuit_3720_current:.2f}A)"
                    color = self.status_colors["CLOSE"]
                else:
                    status_text = "WARNING"
                    details = f"Low Charging (3720 Current: {self.circuit_3720_current:.2f}A)"
                    color = self.status_colors["WARNING"]
                
                # Update the 4830 indicator
                indicator['indicator_canvas'].itemconfig(indicator['indicator_id'], fill=color)
                indicator['indicator_canvas'].itemconfig(indicator['status_text_id'], text=status_text)
                
                # Update last update time
                current_time = time.time()
                indicator['last_update_time'] = current_time
                last_update_str = time.strftime("%H:%M:%S", time.localtime(current_time))
                indicator['last_update_label'].config(text=last_update_str)
                
                # Update details
                indicator['last_status'] = status_text
                indicator['last_details'] = details
                
                # Log the update
                self.gui.log_message(f"Updated 4830 circuit status based on 3720 current: {status_text} - {details}")
                
        except Exception as e:
            self.gui.log_message(f"Error updating 4830 circuit status: {str(e)}")

    def _update_equipment_status(self, message_type, status, details):
        """Update equipment indicator based on received message"""
        for equipment_name, indicator in self.equipment_indicators.items():
            if message_type in indicator['types']:
                # Set color based on status
                color = self.status_colors.get(status, "gray")
                
                # Update indicator
                indicator['indicator_canvas'].itemconfig(indicator['indicator_id'], fill=color)
                indicator['indicator_canvas'].itemconfig(indicator['status_text_id'], text=status)
                
                # Update last update time
                current_time = time.time()
                indicator['last_update_time'] = current_time
                last_update_str = time.strftime("%H:%M:%S", time.localtime(current_time))
                indicator['last_update_label'].config(text=last_update_str)
                
                # Update message count
                indicator['message_count'] += 1
                indicator['count_label'].config(text=str(indicator['message_count']))
                
                # Store last status and details
                indicator['last_status'] = status
                indicator['last_details'] = details
                
                # Store last message for this equipment type
                self.last_messages[equipment_name] = {
                    'timestamp': current_time,
                    'status': status,
                    'details': details
                }
                
                # Update message counts
                if message_type not in self.message_counts:
                    self.message_counts[message_type] = 0
                self.message_counts[message_type] += 1
                
                break

    def _update_gnss_indicator_from_status(self, gnss_data, source_name):
            """Updates the GNSS indicator based on data from a Status message."""
            try:
                status = gnss_data.get('GNSS_status', 0)
                sats_used = gnss_data.get('sats_used', 0)
                
                if 'latitude_deg' in gnss_data and 'longitude_deg' in gnss_data:
                    latitude = gnss_data.get('latitude_deg') / 1e8
                    longitude = gnss_data.get('longitude_deg') / 1e8
                else:
                    latitude, longitude = 0, 0

                if status >= 2:  # 2D or 3D fix
                    status_text = "OK"
                    details = f"Fix: {['NO_FIX', 'TIME_ONLY', '2D_FIX', '3D_FIX'][status]}, Sats: {sats_used}"
                    details += f" (from {source_name} Status)"
                    details += f"\nLat: {latitude:.6f}, Lon: {longitude:.6f}"
                else:
                    status_text = "WARNING"
                    details = f"Fix: {['NO_FIX', 'TIME_ONLY', '2D_FIX', '3D_FIX'][status]}, Sats: {sats_used}"
                    details += f" (from {source_name} Status)"

                # Call the main update function for the "GNSS Receiver" indicator
                self._update_equipment_status("GNSS Fix", status_text, details)

            except Exception as e:
                self.gui.log_message(f"Error updating GNSS from Status message: {str(e)}")
    

    def show_equipment_details(self, equipment_name):
        """Show detailed information about equipment"""
        if equipment_name not in self.equipment_indicators:
            messagebox.showinfo("Info", f"No information available for {equipment_name}")
            return
            
        indicator = self.equipment_indicators[equipment_name]
        
        dialog = tk.Toplevel(self.gui.root)
        dialog.title(f"{equipment_name} Details")
        dialog.geometry("1600x600")
        dialog.transient(self.gui.root)
        dialog.grab_set()
        
        main_frame = ttk.Frame(dialog, padding="10")
        main_frame.pack(fill="both", expand=True)
        
        # Equipment information
        info_frame = ttk.LabelFrame(main_frame, text="Equipment Information", padding="10")
        info_frame.pack(fill="x", pady=(0, 10))
        
        ttk.Label(info_frame, text="Name:", font=('Arial', 9, 'bold')).grid(row=0, column=0, sticky="w", pady=2)
        ttk.Label(info_frame, text=equipment_name, font=('Arial', 9)).grid(row=0, column=1, sticky="w", pady=2)
        
        ttk.Label(info_frame, text="Document Reference:", font=('Arial', 9, 'bold')).grid(row=1, column=0, sticky="w", pady=2)
        ttk.Label(info_frame, text=indicator['doc_ref'], font=('Arial', 9)).grid(row=1, column=1, sticky="w", pady=2)
        
        ttk.Label(info_frame, text="Message Types:", font=('Arial', 9, 'bold')).grid(row=2, column=0, sticky="w", pady=2)
        ttk.Label(info_frame, text=", ".join(indicator['types']), font=('Arial', 9)).grid(row=2, column=1, sticky="w", pady=2)
        
        # Status information
        status_frame = ttk.LabelFrame(main_frame, text="Current Status", padding="10")
        status_frame.pack(fill="x", pady=(0, 10))
        
        ttk.Label(status_frame, text="Status:", font=('Arial', 9, 'bold')).grid(row=0, column=0, sticky="w", pady=2)
        status_label = ttk.Label(status_frame, text=indicator['last_status'], font=('Arial', 9))
        status_label.grid(row=0, column=1, sticky="w", pady=2)
        
        # Set status color
        status_label.config(foreground=self.status_colors.get(indicator['last_status'], "black"))
        
        ttk.Label(status_frame, text="Last Update:", font=('Arial', 9, 'bold')).grid(row=1, column=0, sticky="w", pady=2)
        last_update = indicator['last_update_time']
        if last_update:
            last_update_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(last_update))
        else:
            last_update_str = "Never"
        ttk.Label(status_frame, text=last_update_str, font=('Arial', 9)).grid(row=1, column=1, sticky="w", pady=2)
        
        ttk.Label(status_frame, text="Message Count:", font=('Arial', 9, 'bold')).grid(row=2, column=0, sticky="w", pady=2)
        ttk.Label(status_frame, text=str(indicator['message_count']), font=('Arial', 9)).grid(row=2, column=1, sticky="w", pady=2)
        
        if indicator['last_details']:
            ttk.Label(status_frame, text="Details:", font=('Arial', 9, 'bold')).grid(row=3, column=0, sticky="w", pady=2)
            ttk.Label(status_frame, text=indicator['last_details'], font=('Arial', 9), wraplength=400).grid(row=3, column=1, sticky="w", pady=2)
        
        # Special note for 4830 circuit
        if equipment_name == "Charging Power":
            note_frame = ttk.LabelFrame(main_frame, text="Note", padding="10")
            note_frame.pack(fill="x", pady=(0, 10))
            ttk.Label(note_frame, text="This circuit status is derived from the 3.7V circuit current value.", 
                     font=('Arial', 9, 'italic')).pack()
            ttk.Label(note_frame, text=f"Current 3.7V circuit current: {self.circuit_3720_current:.3f}A", 
                     font=('Arial', 9)).pack()
        
        # Special note for LoRa indicators
        if equipment_name in ["LoRa TX", "LoRa RX"]:
            note_frame = ttk.LabelFrame(main_frame, text="Note", padding="10")
            note_frame.pack(fill="x", pady=(0, 10))
            ttk.Label(note_frame, text="This indicator is updated based on LoRa frames in Status messages.", 
                     font=('Arial', 9, 'italic')).pack()
            
            if equipment_name == "LoRa TX":
                status = "Active" if self.Lora_tx_ind else "Inactive"
                ttk.Label(note_frame, text=f"Current TX Status: {status}", 
                         font=('Arial', 9)).pack()
            else:  # LoRa RX
                status = "Active" if self.Lora_rx_ind else "Inactive"
                ttk.Label(note_frame, text=f"Current RX Status: {status}", 
                         font=('Arial', 9)).pack()
        
        # Status history
        history_frame = ttk.LabelFrame(main_frame, text="Recent Messages", padding="10")
        history_frame.pack(fill="both", expand=True, pady=(0, 10))
        
        # Create a treeview for recent messages
        history_columns = ("Timestamp", "Status", "Details")
        history_tree = ttk.Treeview(history_frame, columns=history_columns, show="headings", height=8)
        
        for col in history_columns:
            history_tree.heading(col, text=col)
            if col == "Timestamp":
                history_tree.column(col, width=120)
            elif col == "Status":
                history_tree.column(col, width=100)
            else:
                history_tree.column(col, width=300)
        
        history_scrollbar = ttk.Scrollbar(history_frame, orient="vertical", command=history_tree.yview)
        history_tree.configure(yscrollcommand=history_scrollbar.set)
        
        history_tree.pack(side="left", fill="both", expand=True)
        history_scrollbar.pack(side="right", fill="y")
        
        # Add recent messages from history
        for item in self.history_tree.get_children():
            values = self.history_tree.item(item, 'values')
            if len(values) >= 4 and values[1] in indicator['types']:
                history_tree.insert("", "end", values=(values[0], values[3], values[4]))
        
        # Close button
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill="x", pady=(10, 0))
        
        ttk.Button(button_frame, text="Close", command=dialog.destroy).pack(side="right")
         # After creating all labels, store them
  

    def clear_results(self):
        """Clear all monitoring results"""
        # Clear history
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
            
        # Reset equipment indicators
        for equipment_name, indicator in self.equipment_indicators.items():
            indicator['indicator_canvas'].itemconfig(indicator['indicator_id'], fill="gray")
            indicator['indicator_canvas'].itemconfig(indicator['status_text_id'], text="NO DATA")
            indicator['last_update_label'].config(text="Never")
            indicator['count_label'].config(text="0")
            indicator['last_status'] = "NO DATA"
            indicator['last_details'] = None
            indicator['last_update_time'] = None
            indicator['message_count'] = 0
            
        # Clear message counts
        self.last_messages = {}
        self.message_counts = {}
        self.lora_stats = {}
        self.circuit_3720_current = 0  # Reset 3720 current
        self.Status_Flags=0
        self.circuit_3720_voltage = 0  # Reset 3720 current

        self.Lora_tx_ind = False  # Reset LoRa indicators
        self.Lora_rx_ind = False
        
     
        self.monitor_status_var.set("Monitoring Stopped")


    def export_log(self):
        """Export the monitoring log to a file"""
        from tkinter import filedialog
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if not filename:
            return
            
        try:
            with open(filename, 'w') as f:
                f.write("Equipment Monitoring Log\n")
                f.write("=" * 50 + "\n\n")
                
                # Write equipment status summary
                f.write("Equipment Status Summary\n")
                f.write("-" * 30 + "\n")
                for equipment_name, indicator in self.equipment_indicators.items():
                    f.write(f"{equipment_name}: {indicator['last_status']}\n")
                    if indicator['last_details']:
                        f.write(f"  Details: {indicator['last_details']}\n")
                    if indicator['last_update_time']:
                        last_update = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(indicator['last_update_time']))
                        f.write(f"  Last Update: {last_update}\n")
                    f.write(f"  Message Count: {indicator['message_count']}\n\n")
                
                # Write 3720/4830 circuit relationship
                f.write("Circuit Relationship\n")
                f.write("-" * 30 + "\n")
                f.write(f"Current 3.7V Circuit (3720) Current: {self.circuit_3720_current:.3f}A\n")
                f.write("4830 Circuit Status is derived from 3720 current value:\n")
                f.write("  - Current > 0.1A: OK (Charging Active)\n")
                f.write("  - Current ≈ 0A: CLOSE (Not Charging)\n")
                f.write("  - Otherwise: WARNING (Low Charging)\n\n")
                
                # Write LoRa status
                f.write("LoRa Status\n")
                f.write("-" * 30 + "\n")
                f.write(f"LoRa TX Status: {'Active' if self.Lora_tx_ind else 'Inactive'}\n")
                f.write(f"LoRa RX Status: {'Active' if self.Lora_rx_ind else 'Inactive'}\n\n")
                
                # Write LoRa statistics
                f.write("LoRa Statistics\n")
                f.write("-" * 30 + "\n")
                for node_id, stats in self.lora_stats.items():
                    f.write(f"Node {node_id}:\n")
                    f.write(f"  TX Frames: {stats['tx_frames']}\n")
                    f.write(f"  RX Frames: {stats['rx_frames']}\n")
                    if stats['last_rssi'] is not None:
                        f.write(f"  Last RSSI: {stats['last_rssi']} dBm\n")
                    if stats['last_snr'] is not None:
                        f.write(f"  Last SNR: {stats['last_snr']} dB\n")
                    f.write("\n")
                
                # Write message history
                f.write("Message History\n")
                f.write("-" * 30 + "\n")
                for item in self.history_tree.get_children():
                    values = self.history_tree.item(item, 'values')
                    if len(values) >= 5:
                        f.write(f"{values[0]} - {values[1]} from Node {values[2]} - {values[3]}\n")
                        f.write(f"  Details: {values[4]}\n\n")
            
            messagebox.showinfo("Export Complete", f"Log exported to {filename}")
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export log: {str(e)}")

    def on_history_item_double_click(self, event):
        """Handle double-click on history item"""
        selection = self.history_tree.selection()
        if not selection:
            return
            
        item = selection[0]
        item_values = self.history_tree.item(item, 'values')
        
        # Show message details
        timestamp, msg_type, node_id, status, details = item_values
        
        messagebox.showinfo(
            f"Message Details - {msg_type}",
            f"Timestamp: {timestamp}\n"
            f"Message Type: {msg_type}\n"
            f"Node ID: {node_id}\n"
            f"Status: {status}\n"
            f"Details: {details}"
        )

class MultiPortDroneCANGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("DS-Multi-Port DroneCAN emulator and Tester")
        self.root.geometry("1300x1100")
        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=5)
     
        
        # Create tabs
        self.comm_tab = ttk.Frame(self.notebook)
        self.node_props_tab = ttk.Frame(self.notebook)
        self.logging_tab = ttk.Frame(self.notebook)  
        self.status_tab = ttk.Frame(self.notebook)
        self.equipment_test_tab = ttk.Frame(self.notebook)

        self.notebook.add(self.comm_tab, text="Communication")
        self.notebook.add(self.node_props_tab, text="Node Properties")
        self.notebook.add(self.logging_tab, text="Node Logging")  
        # self.notebook.add(self.status_tab, text="Status Monitor") 
        self.notebook.add(self.equipment_test_tab , text="equipment test")  

        # Multiple communication modules
        self.comm_modules = {}  # Dictionary: {port: DroneCANCommModule}
        self.connected_ports = set()
        # Message counters per port
        self.message_counters = {}  # {port: {'sent': 0, 'received': 0}}
        self.logger_instance = DroneCANLogger()
        # Broadcasting variables per port
        self.broadcast_threads = {}
        self.is_broadcasting = {}
        self.running = {}
        self.port_filters = {}  # {port: BooleanVar}
          # Node tracking
        self.online_nodes = {}  # {node_id: node_info}
        # Create received messages window
        # self._recv_window = tk.Toplevel(self.root)
        # self._recv_window.title("Received DroneCAN Messages - All Ports")
        # self._recv_window.geometry("900x600")
        # self._recv_text = scrolledtext.ScrolledText(self._recv_window, state="disabled")
        # self._recv_text.pack(fill="both", expand=True)
        # self._recv_window.protocol("WM_DELETE_WINDOW", self.on_close)
        self.start_node_cleanup_monitor() 
        # Message colors
        self.message_colors = {
            'NodeStatus': 'green',
            'PowerCircuitStatus': 'orange',
            'GNSSFix': 'blue',
            'GNSSFix2': 'darkblue',
            'BatteryInfo': 'purple',
            'DeviceTemperature': 'red',
            'Status': 'magenta',
            'StaticTemperature': 'cyan',
            'RawIMU': 'brown',
            'AHRS_Solution': 'teal',
            'ActuatorStatus': 'olive',
            'CameraGimbalStatus': 'pink',
            'IndicatedAirspeed': 'navy',
            'TrueAirspeed': 'steelblue',
            'default': 'black'
        }
        
        self.status_monitor = StatusMonitor(self)
        self.create_widgets()
        self.create_node_properties_tab()
        self.create_status_monitor_tab()
        self.update_port_list()
        # Create logging frame AFTER all tabs are created
        self.node_logging_frame = NodeLoggingFrame(self.logging_tab, self)
        self.node_logging_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.equipment_test_frame = EquipmentTestFrame(self.equipment_test_tab, self)
        self.equipment_test_frame.pack(fill="both", expand=True, padx=10, pady=10)

        
    def log_node_message(self, message_data):
        if hasattr(self, 'node_logging_frame'):
            self.node_logging_frame.log_message(message_data) 
    def create_node_properties_tab(self):
        """Create the node properties tab"""
        self.node_properties_frame = NodePropertiesFrame(self.node_props_tab, self)
        self.node_properties_frame.pack(fill="both", expand=True, padx=10, pady=10)

    def create_status_monitor_tab(self):
        """Create the status monitor in its own tab"""
        # Create status monitor in the status tab
        self.status_frame = ttk.LabelFrame(self.status_tab, text="Equipment Status Monitor", padding="10")
        self.status_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        # start/stop monitoring buttons
        monitor_control_frame = ttk.Frame(self.status_frame)
        monitor_control_frame.pack(fill="x", pady=(0, 10))
        
        self.start_monitor_btn = ttk.Button(
            monitor_control_frame, 
            text="Start Monitoring", 
            command=self.start_status_monitoring
        )
        self.start_monitor_btn.pack(side="left", padx=(0, 10))
        
        self.stop_monitor_btn = ttk.Button(
            monitor_control_frame, 
            text="Stop Monitoring", 
            command=self.stop_status_monitoring,
            state="disabled"
        )
        self.stop_monitor_btn.pack(side="left")
        
        # Status label
        self.monitor_status_var = tk.StringVar(value="Monitoring: Stopped")
        ttk.Label(monitor_control_frame, textvariable=self.monitor_status_var).pack(side="left", padx=(20, 0))
        
        # Create the status monitor GUI
        self.status_monitor_gui = StatusMonitorGUI(self.status_frame, self.status_monitor)
        
        # Initialize monitoring state
        self.monitoring_active = False

        # Integration with main GUI

    def update_status_monitor(self, message):
        try:
            if not hasattr(self, 'status_monitor') or not self.monitoring_active:
                return
                
            port = message.get('port', 'Unknown')
            decoded_data = message.get('decoded_data', {})
            source_node = message.get('source_node_id')
            
            # Get message type
            message_type = "Unknown"
            comm_module = self.comm_modules.get(port)
            if comm_module and hasattr(comm_module, 'message_handler'):
                data_type_id = message.get('data_type_id', 0)
                message_type = comm_module.message_handler.get_message_type_by_id(data_type_id) or f"ID:{data_type_id}"
            
            # Parse equipment status
            equipment_data = self.status_monitor.parse_equipment_status(decoded_data, message_type)
            
            if equipment_data:
                # Update status monitor
                self.status_monitor.update_status(port, message_type, equipment_data)
                
                # Update GUI display
                if hasattr(self, 'status_monitor_gui'):
                    monitored_data = self.status_monitor.get_monitored_equipment(port)
                    if monitored_data:
                        self.root.after(0, lambda: self.status_monitor_gui.update_status_display(port, monitored_data))
                        
        except Exception as e:
            self.log_message(f"Error updating status monitor: {e}") 
    def start_status_monitoring(self):
        """Start the status monitoring"""
        if not self.connected_ports:
            messagebox.showwarning("Warning", "No ports connected. Please connect to at least one port first.")
            return
            
        self.monitoring_active = True
        self.start_monitor_btn.config(state="disabled")
        self.stop_monitor_btn.config(state="normal")
        self.monitor_status_var.set("Monitoring: Active")
        
        # Start monitoring thread
        self.monitoring_thread = threading.Thread(target=self._monitoring_worker, daemon=True)
        self.monitoring_thread.start()
        
        self.log_message("Status monitoring started")

    def stop_status_monitoring(self):
        """Stop the status monitoring"""
        self.monitoring_active = False
        self.start_monitor_btn.config(state="normal")
        self.stop_monitor_btn.config(state="disabled")
        self.monitor_status_var.set("Monitoring: Stopped")
        self.log_message("Status monitoring stopped")

    def log_node_message(self, message_data):
        """Log a node message to the logging system"""
        if hasattr(self, 'node_logging_frame'):
            self.node_logging_frame.log_message(message_data)

            
    def _monitoring_worker(self):
        """Background worker for status monitoring"""
        while self.monitoring_active:
            try:
                # Update status display periodically
                if hasattr(self, 'status_monitor_gui'):
                    # Get current status from all ports
                    for port in self.connected_ports:
                        monitored_data = self.status_monitor.get_monitored_equipment(port)
                        if monitored_data:
                            # Schedule GUI update in main thread
                            self.root.after(0, lambda p=port, d=monitored_data: 
                                          self.status_monitor_gui.update_status_display(p, d))
                
                time.sleep(1.0)  # Update every second
            except Exception as e:
                self.log_message(f"Status monitoring error: {str(e)}")
                time.sleep(2.0)
       

  

    def create_widgets(self):
        # Multi-port connection frame
        conn_frame = ttk.LabelFrame(self.comm_tab, text="Multi-Port Connection", padding="10")
        conn_frame.pack(fill="x", padx=10, pady=5)
        # Port selection
        ttk.Label(conn_frame, text="Serial Port:").grid(row=0, column=0, sticky="w")
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(conn_frame, textvariable=self.port_var, width=20)
        self.port_combo.grid(row=0, column=1, padx=5)
        # Refresh ports button
        ttk.Button(conn_frame, text="Refresh Ports", command=self.update_port_list).grid(row=0, column=2, padx=5)
        # Node ID for connection
        ttk.Label(conn_frame, text="Node ID:").grid(row=0, column=3, padx=(20, 5), sticky="w")
        self.node_id_var = tk.StringVar(value="25")
        ttk.Entry(conn_frame, textvariable=self.node_id_var, width=8).grid(row=0, column=4, padx=5)
        # Connection status
        self.status_var = tk.StringVar(value="No ports connected")
        ttk.Label(conn_frame, text="Status:").grid(row=0, column=5, padx=(20, 5), sticky="w")
        self.status_label = ttk.Label(conn_frame, textvariable=self.status_var, foreground="red")
        self.status_label.grid(row=0, column=6, sticky="w")
        # Adapter settings section
        adapter_frame = ttk.LabelFrame(conn_frame, text="Adapter Settings", padding="5")
        adapter_frame.grid(row=1, column=0, columnspan=7, sticky="ew", pady=5)
        # Bus Number
        ttk.Label(adapter_frame, text="Bus Number:").grid(row=0, column=0, sticky="w")
        self.bus_number_var = tk.StringVar(value="1")
        bus_number_combo = ttk.Combobox(adapter_frame, textvariable=self.bus_number_var, width=10)
        bus_number_combo['values'] = ["1", "2", "3", "4"]
        bus_number_combo.grid(row=0, column=1, padx=5, sticky="w")
        # CAN bus bit rate
        ttk.Label(adapter_frame, text="CAN bus bit rate:").grid(row=0, column=2, padx=(20, 5), sticky="w")
        self.can_bitrate_var = tk.StringVar(value="1000000")
        can_bitrate_combo = ttk.Combobox(adapter_frame, textvariable=self.can_bitrate_var, width=15)
        can_bitrate_combo['values'] = ["125000", "250000", "500000", "1000000"]
        can_bitrate_combo.grid(row=0, column=3, padx=5, sticky="w")
        # Adapter baud rate (serial port)
        ttk.Label(adapter_frame, text="Adapter baud rate:").grid(row=0, column=4, sticky="w")
        self.serial_baudrate_var = tk.StringVar(value="921600")
        serial_baudrate_combo = ttk.Combobox(adapter_frame, textvariable=self.serial_baudrate_var, width=15)
        serial_baudrate_combo["values"] = ["115200", "230400", "460800","921600", "1000000" , "2000000"]
        serial_baudrate_combo.grid(row=0, column=5, padx=5, sticky="w")
        # Connect/Disconnect buttons
        self.connect_btn = ttk.Button(conn_frame, text="Connect to Port", command=self.connect)
        self.connect_btn.grid(row=0, column=10, pady=5, sticky="w")
        self.disconnect_btn = ttk.Button(conn_frame, text="Disconnect Selected", command=self.disconnect_selected, state="disabled")
        self.disconnect_btn.grid(row=0, column=11, pady=5, sticky="w")
        self.disconnect_all_btn = ttk.Button(conn_frame, text="Disconnect All", command=self.disconnect_all, state="disabled")
        self.disconnect_all_btn.grid(row=0, column=12, pady=5, sticky="w")
        # Connected ports display
        self.connected_ports_frame = ttk.LabelFrame(conn_frame, text="Connected Ports", padding="5")
        self.connected_ports_frame.grid(row=0, column=13, columnspan=4, sticky="ew", pady=5, padx=5)
        self.connected_ports_label = ttk.Label(self.connected_ports_frame, text="No ports connected")
        self.connected_ports_label.pack(fill="x")
        # Port status treeview
        port_status_frame = ttk.LabelFrame(self.comm_tab, text="Port Status", padding="10")
        port_status_frame.pack(fill="x", padx=10, pady=5)
        columns = ("Port", "Node ID", "Status", "Messages Sent", "Messages Received")
        self.port_tree = ttk.Treeview(port_status_frame, columns=columns, show="headings", height=4)
        for col in columns:
            self.port_tree.heading(col, text=col)
            self.port_tree.column(col, width=120)
        self.port_tree.pack(fill="both", expand=True)

         # Online nodes frame
        nodes_frame = ttk.LabelFrame(self.comm_tab, text="Online nodes (double click for more options)", padding="10")
        nodes_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Create treeview for online nodes
        columns = ("NID", "Name", "Mode", "Health", "Uptime", "VSSC")
        self.online_nodes_tree = ttk.Treeview(nodes_frame, columns=columns, show="headings", height=3)
        self.online_nodes_tree.tag_configure('health_ok', background='lightgreen')
        self.online_nodes_tree.tag_configure('health_warning', background='yellow')
        self.online_nodes_tree.tag_configure('health_error', background='salmon')
        self.online_nodes_tree.tag_configure('health_critical', background='red', foreground='white')
        
        # Configure columns
        for col in columns:
            self.online_nodes_tree.heading(col, text=col)
            self.online_nodes_tree.column(col, width=100)
        
        self.online_nodes_tree.pack(fill="both", expand=True, pady=(0, 5))
        
        # Bind double-click event
        self.online_nodes_tree.bind("<Double-1>", self.on_node_double_click)
        
        
        
        # Packet configuration frame
        packet_frame = ttk.LabelFrame(self.comm_tab, text="Packet Broadcasting", padding="10")
        packet_frame.pack(fill="x", padx=10, pady=5)

        # Add port selection for packet sending
        ttk.Label(packet_frame, text="Broadcast via Port:").grid(row=0, column=0, sticky="w")
        self.packet_port_var = tk.StringVar()
        self.packet_port_combo = ttk.Combobox(packet_frame, textvariable=self.packet_port_var, width=15)
        self.packet_port_combo.grid(row=0, column=1, padx=5, sticky="w")

        ttk.Label(packet_frame, text="Packet Type:").grid(row=0, column=2, sticky="w")
        self.packet_type_var = tk.StringVar()
        self.packet_type_combo = ttk.Combobox(packet_frame, textvariable=self.packet_type_var, width=30)
        self.packet_type_combo['values'] = [
            "Get Node Info",
            "Get Transport Stats", 
            "Restart Node",
            "Get/Set Parameter",
            "Execute Parameter Opcode",
            "Begin Firmware Update",
            "Node Status (Broadcast)",
            "Power Circuit Status",
            "GNSS Fix",
            "Device Temperature",
            "Battery Info" , 
            "Camera Gimbal Status",
            "Static Temperature",
            "Static Pressure",
            "RawAirData",
            "Sideslip",
            "Angle of Attack",
            "Indicated Airspeed",
            "True Airspeed",
            "Raw IMU",
            "Magnetic Field Strength",
            "Magnetic Field Strength 2",
            "AHRS Solution",
            "Actuator Status" ,
            "Panic"
        ]
        self.packet_type_combo.grid(row=0, column=3, padx=5, sticky="w")
        self.packet_type_combo.bind("<<ComboboxSelected>>", self.on_packet_type_changed)

        # Send mode: Once vs Periodic
        self.send_mode_var = tk.StringVar(value="once")
        ttk.Radiobutton(packet_frame, text="Send Once", variable=self.send_mode_var, value="once").grid(row=0, column=4, padx=5, sticky="w")
        ttk.Radiobutton(packet_frame, text="Send Periodically", variable=self.send_mode_var, value="periodic").grid(row=0, column=5, padx=5, sticky="w")

        # Period entry
        ttk.Label(packet_frame, text="Interval (s):").grid(row=0, column=6, padx=(5,0), sticky="w")
        self.periodic_interval_var = tk.StringVar(value="1.0")
        self.periodic_interval_entry = ttk.Entry(packet_frame, textvariable=self.periodic_interval_var, width=6)
        self.periodic_interval_entry.grid(row=0, column=7, padx=5, sticky="w")

        # Dynamic parameter frame
        self.param_frame = ttk.Frame(packet_frame)
        self.param_frame.grid(row=1, column=0, columnspan=8, sticky="ew", pady=10)

        # Send button
        self.send_btn = ttk.Button(packet_frame, text="Send Packet", command=self.broadcast_packet, state="disabled")
        self.send_btn.grid(row=2, column=0, pady=5, sticky="w")
        self.stop_periodic_btn = ttk.Button(packet_frame, text="Stop Periodic Broadcast", 
                                   command=self.stop_periodic_broadcast, state="disabled")
        self.stop_periodic_btn.grid(row=2, column=1, pady=5, sticky="w", padx=(10, 0))
     

        # Received messages frame
        recv_frame = ttk.LabelFrame(self.comm_tab, text="Received Messages", padding="10")
        recv_frame.pack(fill="both", expand=True, padx=10, pady=5)
        # Received messages display
        self.recv_text = scrolledtext.ScrolledText(recv_frame, height=4, state="disabled")
        self.recv_text.pack(fill="both", expand=True, side="top")
        # Configure tags for text widgets
        self.recv_text.tag_configure("default", foreground="black")
        # self._recv_text.tag_configure("default", foreground="black")
        for msg_type, color in self.message_colors.items():
            self.recv_text.tag_configure(msg_type, foreground=color)
            # self._recv_text.tag_configure(msg_type, foreground=color)
        # Clear button
        clear_btn_frame = ttk.Frame(recv_frame)
        clear_btn_frame.pack(fill="x", pady=(5, 0))
        ttk.Button(clear_btn_frame, text="Clear Display", command=self.clear_received_messages).pack(side="right")
       
        #     cb = ttk.Checkbutton(filter_frame, text=msg_type, variable=var)
        #     cb.grid(row=filter_row, column=filter_col, padx=5, pady=2, sticky="w")
        #     filter_col += 1
        #     if filter_col >= 8:
        #         filter_col = 0
        #         filter_row += 1
        # ttk.Button(filter_frame, text="Select All", command=self.select_all_filters).grid(row=filter_row+1, column=0, padx=5, pady=5)
        # ttk.Button(filter_frame, text="Clear All", command=self.clear_all_filters).grid(row=filter_row+1, column=1, padx=5, pady=5)
        
        # # Port Filters
        # port_filter_frame = ttk.LabelFrame(self.comm_tab, text="Port Filters", padding="5")
        # port_filter_frame.pack(fill="x", padx=10, pady=(0, 5))

        # self.port_filter_container = ttk.Frame(port_filter_frame)
        # self.port_filter_container.pack(fill="x")
        # # Port filter buttons
        # btn_frame = ttk.Frame(port_filter_frame)
        # btn_frame.pack(fill="x", pady=(5, 0))
        # ttk.Button(btn_frame, text="Select All Ports", command=self.select_all_ports).pack(side="left", padx=5)
        # ttk.Button(btn_frame, text="Clear All Ports", command=self.clear_all_ports).pack(side="left", padx=5)

      # We'll populate this dynamically when ports connect
        
        
        # Communication log frame
        log_frame = ttk.LabelFrame(self.comm_tab, text="Communication Log", padding="10")
        log_frame.pack(fill="both", expand=True, padx=10, pady=5)
        # Log display
        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, state="disabled")
        self.log_text.pack(fill="both", expand=True)
       

    
    def on_node_double_click(self, event):
        """Handle double-click on a node in the online nodes tree"""
        selection = self.online_nodes_tree.selection()
        if selection:
            item = selection[0]
            node_id = int(self.online_nodes_tree.item(item, "values")[0])
            self.select_node(node_id)
            
    def select_node(self, node_id):
        """Select a node and show its properties"""
        node_info = self.get_node_info(node_id)
        if node_info:
            self.node_properties_frame.update_node_info(node_info)
            # Switch to node properties tab
            self.notebook.select(1)  # Node Properties tab is index 1
            self.log_message(f"Selected node {node_id} for detailed view")

          
            
    def get_node_info(self, node_id):
        """Get detailed information about a node"""
        # Get basic info from online nodes
        basic_info = self.online_nodes.get(node_id, {})
        
        # Create comprehensive node info
        node_info = {
            'node_id': node_id,
            'name': f"Node_{node_id}",  # Default name
            'mode': basic_info.get('mode', 7),
            'health': basic_info.get('health', 3),
            'uptime_sec': basic_info.get('uptime_sec', 0),
            'vendor_code': basic_info.get('vendor_code', 0),
            'software_version': '1.30',  # Example - you would get this from GetNodeInfo
            'hardware_version': '2.0',   # Example
            'hardware_uid': '00 00 34 07 03 50 01 24 00 00 00 00 00 00 00 00'  # Example
        }
        
        return node_info
    
    def update_online_nodes_display(self):
        """Update the online nodes tree with current node information"""
        # Clear existing items
        for item in self.online_nodes_tree.get_children():
            self.online_nodes_tree.delete(item)
        
        # Add nodes
        for node_id, info in self.online_nodes.items():
            # Format uptime
            uptime_sec = info.get('uptime_sec', 0)
            uptime_str = f"{uptime_sec//3600:02d}:{(uptime_sec%3600)//60:02d}:{uptime_sec%60:02d}"
            # Inside your loop over nodes
            health = info.get('health', 3)   # default to 3 (critical)
            # print(info)
            if health == 0:
                tags = ('health_ok',)
            elif health == 1:
                tags = ('health_warning',)
            elif health == 2:
                tags = ('health_error',)
            else:   # health == 3
                tags = ('health_critical',)

            self.online_nodes_tree.insert("", "end", values=(
                node_id,
                f"Node_{node_id}",
                self.get_mode_string(info.get('mode', 7)),
                self.get_health_string(health),
                uptime_str,
                hex(info.get('vendor_code', 0))
            ), tags=tags)    # <-- pass the tag(s)
            
            # # Add to tree
            # self.online_nodes_tree.insert("", "end", values=(
            #     node_id,
            #     f"Node_{node_id}",  # You can get actual name from GetNodeInfo
            #     self.get_mode_string(info.get('mode', 7)),
            #     self.get_health_string(info.get('health', 3)),
            #     uptime_str,
            #     hex(info.get('vendor_code', 0))
            # ))

    def handle_node_status_message(self, message):
        try:
            node_id = message.get('source_node_id')
            decoded_data = message.get('decoded_data', {})
            
            if not node_id or not decoded_data:
                return
                
            if node_id not in self.online_nodes:
                self.online_nodes[node_id] = {}
                self.log_message(f"Discovered new node: {node_id}")
            
            # Update node info
            self.online_nodes[node_id].update({
                'uptime_sec': decoded_data.get('uptime_sec', 0),
                'health': decoded_data.get('health', 3),
                'mode': decoded_data.get('mode', 7),
                'vendor_code': decoded_data.get('vendor_specific_status_code', 0),
                'last_seen': time.time()  # Track when we last heard from this node
            })
            
            # Update online nodes display
            self.update_online_nodes_display()
        except Exception as e:
            self.log_message(f"Error handling node status: {e}")



    def cleanup_old_nodes(self):
        """Remove nodes that haven't been seen in a while"""
        current_time = time.time()
        timeout = 30  # 30 seconds timeout
        
        nodes_to_remove = []
        for node_id, info in self.online_nodes.items():
            last_seen = info.get('last_seen', 0)
            if current_time - last_seen > timeout:
                nodes_to_remove.append(node_id)
        
        for node_id in nodes_to_remove:
            del self.online_nodes[node_id]
            self.log_message(f"Node {node_id} timed out")
        
        if nodes_to_remove:
            self.update_online_nodes_display()
    def start_node_cleanup_monitor(self):
        """Start periodic cleanup of old nodes"""
        def cleanup_worker():
            while True:
                self.cleanup_old_nodes()
                time.sleep(10)  # Check every 10 seconds
    
        threading.Thread(target=cleanup_worker, daemon=True).start()

    def get_mode_string(self, mode):
        mode_map = {0: "OPERATIONAL", 1: "INITIALIZATION", 2: "MAINTENANCE", 
                    3: "SOFTWARE_UPDATE", 7: "OFFLINE"}
        return mode_map.get(mode, "UNKNOWN")

    def get_health_string(self, health):
        health_map = {0: "OK", 1: "WARNING", 2: "ERROR", 3: "CRITICAL"}
        return health_map.get(health, "UNKNOWN")

    def update_port_list(self):
        """Update the list of available serial ports"""
        ports = [port.device for port in serial.tools.list_ports.comports()]
        self.port_combo['values'] = ports
        if ports and not self.port_var.get():
            self.port_var.set(ports[0])
    def get_selected_port(self):
        """Get the currently selected port for node operations"""
        port = self.packet_port_var.get()
        if port and port in self.comm_modules:
            return port
        
        # Fallback to first connected port
        if self.connected_ports:
            return list(self.connected_ports)[0]
        
        return None

    def update_connected_ports_display(self):
        """Update the display of connected ports and UI state"""
        connected_count = len(self.connected_ports)
        if connected_count > 0:
            ports_text = ", ".join(self.connected_ports)
            self.connected_ports_label.config(text=ports_text)
            self.status_var.set(f"Connected to {connected_count} port(s)")
            self.status_label.config(foreground="green")
            port_list = list(self.connected_ports)
            self.packet_port_combo['values'] = port_list
            # self.broadcast_port_combo['values'] = port_list
            if not self.packet_port_var.get() and port_list:
                self.packet_port_var.set(port_list[0])
            # if not self.broadcast_port_var.get() and port_list:
            #     self.broadcast_port_var.set(port_list[0])
            self.disconnect_btn.config(state="normal")
            self.disconnect_all_btn.config(state="normal")
            self.send_btn.config(state="normal")
            # self.broadcast_btn.config(state="normal")
        else:
            self.connected_ports_label.config(text="No ports connected")
            self.status_var.set("No ports connected")
            self.status_label.config(foreground="red")
            self.packet_port_combo.set('')
            # self.broadcast_port_combo.set('')
            self.disconnect_btn.config(state="disabled")
            self.disconnect_all_btn.config(state="disabled")
            self.send_btn.config(state="disabled")
        
        # Update port status display
        self.update_port_status()
        
        # Update port filters in logging tab - FIXED: Check if attribute exists and call method
        if hasattr(self, 'node_logging_frame') and self.node_logging_frame:
            try:
                self.node_logging_frame.update_port_filters()
            except Exception as e:
                self.log_message(f"Error updating port filters: {str(e)}")
        
        # Update online nodes display
        self.update_online_nodes_display()

    def connect(self):
        port = self.port_var.get()
        if not port:
            messagebox.showerror("Error", "Please select a serial port")
            return

        if port in self.comm_modules:
            messagebox.showinfo("Info", f"Port {port} is already connected")
            return

        try:
            node_id = int(self.node_id_var.get())
            if not (1 <= node_id <= 127):
                raise ValueError("Node ID must be between 1 and 127")
        except ValueError as e:
            messagebox.showerror("Invalid Node ID", f"Invalid Node ID: {e}")
            return
        current = int(self.node_id_var.get())
        
        # 🔍 Check if Node ID is already in use
        if self.is_node_id_in_use(node_id):
            messagebox.showwarning(
                "Node ID Conflict",
                f"Node ID {node_id} is already in use by another connected port.\n"
                "Please choose a different Node ID."
            )
            return  # Do not connect

        serial_baudrate = int(self.serial_baudrate_var.get())
        can_bitrate = int(self.can_bitrate_var.get())
        bus_number = int(self.bus_number_var.get())
        node_id = int(self.node_id_var.get())
        self.log_message(f"Connecting to {port} (Serial: {serial_baudrate}, CAN: {can_bitrate}, Node ID: {node_id})...")
        try:
            comm_module = DroneCANCommModule(port, baudrate=serial_baudrate, logger=self.logger_instance)
            comm_module.can_bitrate = can_bitrate
            comm_module.bus_number = bus_number
            if comm_module.connect(node_id=node_id):
                self.comm_modules[port] = comm_module
                self.connected_ports.add(port)
                self.message_counters[port] = {'sent': 0, 'received': 0}
                self.log_message(f"Connection established successfully to {port}")
                self.start_message_monitoring(port)
                
                # Ensure display is updated including port filters
                self.update_connected_ports_display()
                
                self.node_id_var.set(current+1 if current <127 else 1) 
            else:
                self.log_message(f"Failed to establish connection to {port}")
                messagebox.showerror("Connection Error", f"Failed to connect to {port}")
        except Exception as e:
            self.log_message(f"Connection error to {port}: {str(e)}")
            messagebox.showerror("Connection Error", f"Error connecting to {port}: {str(e)}")

    def disconnect_selected(self):
        port = self.port_var.get()
        if not port or port not in self.comm_modules:
            messagebox.showerror("Error", "Please select a connected port to disconnect")
            return
        try:
            comm_module = self.comm_modules[port]
            comm_module.disconnect()
            if port in self.comm_modules:
                del self.comm_modules[port]
            if port in self.message_counters:
                del self.message_counters[port]
            self.connected_ports.discard(port)
            self.log_message(f"Disconnected from {port}")
            
            # Ensure display is updated including port filters
            self.update_connected_ports_display()
            
        except Exception as e:
            self.log_message(f"Error disconnecting from {port}: {str(e)}")

    def disconnect_all(self):
        if not self.comm_modules:
            messagebox.showinfo("Info", "No ports are connected")
            return
        for port, comm_module in list(self.comm_modules.items()):
            try:
                comm_module.disconnect()
                if port in self.message_counters:
                    del self.message_counters[port]
                self.connected_ports.discard(port)
                self.log_message(f"Disconnected from {port}")
            except Exception as e:
                self.log_message(f"Error disconnecting from {port}: {str(e)}")
        self.comm_modules.clear()
        self.connected_ports.clear()
        
        # Ensure display is updated including port filters
        self.update_connected_ports_display()
        
        self.log_message("Disconnected from all ports")
        # if hasattr(self, '_recv_window') and self._recv_window.winfo_exists():
        #     self._recv_window.destroy()

    def update_port_status(self):
        for item in self.port_tree.get_children():
            self.port_tree.delete(item)
        for port, comm_module in self.comm_modules.items():
            status = "Connected" if comm_module.running else "Disconnected"
            node_id = comm_module.node_id if hasattr(comm_module, 'node_id') else "N/A"
            sent_count = self.message_counters.get(port, {}).get('sent', 0)
            recv_count = self.message_counters.get(port, {}).get('received', 0)
            self.port_tree.insert("", "end", values=(port, node_id, status, sent_count, recv_count))

    def start_message_monitoring(self, port):
        def monitor():
            comm_module = self.comm_modules.get(port)
            while comm_module and comm_module.running:
                try:
                    messages = comm_module.get_received_messages()
                    for msg in messages:
                        msg['port'] = port
                        if port in self.message_counters:
                            self.message_counters[port]['received'] += 1
                        self.display_received_message(msg)
                except Exception as e:
                    self.log_message(f"Error in message monitoring for {port}: {str(e)}")
                time.sleep(0.1)
        threading.Thread(target=monitor, daemon=True).start()
    def _handle_get_node_info_response(self, response_data):
        """Handle GetNodeInfo response from nodes"""
        try:
            if not response_data:
                return
                
            source_node = response_data.get('source_node_id')
            decoded_data = response_data.get('decoded_data', {})
            
            # Log the response
            node_name = "Unknown"
            if 'name' in decoded_data:
                name_data = decoded_data['name']
                if isinstance(name_data, (list, tuple)):
                    node_name = ''.join(chr(b) for b in name_data if b != 0)
                else:
                    node_name = str(name_data)
            
            self.log_message(f"Received GetNodeInfo response from node {source_node}: {node_name}")
            
            # Update equipment test frame if it exists
            if hasattr(self, 'equipment_test_frame') and self.equipment_test_frame:
                # This will allow the equipment test frame to process the response
                pass
                
        except Exception as e:
            self.log_message(f"Error handling GetNodeInfo response: {str(e)}")
    def display_received_message(self, message):
        try:
            if not isinstance(message, dict):
                return
            port = message.get('port', 'Unknown')
            timestamp = time.strftime("%H:%M:%S")
            source_node = message.get('source_node_id', 'Unknown')
            data_type_id = message.get('data_type_id', 'Unknown')
            decoded_data = message.get('decoded_data', {})
            message_type = "Unknown"
            comm_module = self.comm_modules.get(port)
            if comm_module and hasattr(comm_module, 'message_handler'):
                message_type = comm_module.message_handler.get_message_type_by_id(data_type_id) or f"ID:{data_type_id}"
            if message_type == 'NodeStatus' and decoded_data:
                self.handle_node_status_message(message)
            
            # Handle GetNodeInfo responses to update node information
            if message_type == 'GetNodeInfo' and decoded_data:
                self._handle_get_node_info_response(message)
         
            port = message.get('port', 'Unknown')
         
            msg_text = f"[{timestamp}] [{port}] From Node {source_node}: {message_type}\n"
            # if message_type == 'NodeStatus' and decoded_data:
            #     msg_text += f"Uptime: {decoded_data.get('uptime_sec', 'N/A')}s, "
            #     msg_text += f"Health: {decoded_data.get('health', 'N/A')}, "
            #     msg_text += f"Mode: {decoded_data.get('mode', 'N/A')}"
            #     msg_text += f"SubMode: {decoded_data.get('sub_mode', 'N/A')}"
            #     msg_text += f"MVendorCodeode: {decoded_data.get('vendor_specific_status_code', 'N/A')}\n"
            if message_type == 'NodeStatus' and decoded_data:
                msg_text += f"    Uptime: {decoded_data.get('uptime_sec', 'N/A')}s, "
                msg_text += f"Health: {decoded_data.get('health', 'N/A')}, "
                msg_text += f"Mode: {decoded_data.get('mode', 'N/A')}, "
                msg_text += f"Sub-mode: {decoded_data.get('sub_mode', 'N/A')}, "
                 # Safely convert Vendor Code to Hexadecimal
                v_code = decoded_data.get('vendor_specific_status_code')
                # If it's an integer, format as 0x00. Otherwise, show 'N/A'
                v_code_hex = f"0x{v_code:02X}" if isinstance(v_code, int) else 'N/A'
                
                msg_text += f"Vendor Code: {v_code_hex}\n"

                # msg_text += f"Vendor Code: {decoded_data.get('vendor_specific_status_code', 'N/A')}\n"

            elif message_type == 'PowerCircuitStatus' and decoded_data:
                msg_text += f"    Circuit: {decoded_data.get('circuit_id', 'N/A')}, "
                msg_text += f"Voltage: {decoded_data.get('voltage', 'N/A')}V, "
                msg_text += f"Current: {decoded_data.get('current', 'N/A')}A\n"  

            
            elif message_type == 'Status' and decoded_data:
                bmode = decoded_data.get('Bmode', 'N/A')
                tx_info = decoded_data.get('TxLinkInfo', 'N/A')
                rx_info = decoded_data.get('RxLinkInfo', 'N/A')
                msg_text += f"    Beacon Mode: {bmode}, TX Link: {tx_info}, RX Link: {rx_info}\n"
                # # Local LoRa
                local_lora = decoded_data.get('LocalLoraInfo')
                if local_lora:
                    msg_text += f"    Local LoRa - TX: {local_lora.get('frames_tx', 'N/A')}, "
                    msg_text += f"RX: {local_lora.get('frames_rx', 'N/A')}, "
                    msg_text += f"RSSI: {local_lora.get('RSSI', 'N/A')} dBm, "
                    msg_text += f"SNR: {local_lora.get('SNR', 'N/A')} dB\n"
                else:
                    msg_text += "    Local LoRa: N/A\n"
                    # Local GNSS
                local_gnss = decoded_data.get('LocalGnssInfo')
                if local_gnss:
                    lat = local_gnss.get('longitude_deg')
                    lon = local_gnss.get('latitude_deg')
                    sats = local_gnss.get('sats_used', 'N/A')
                    gstat = local_gnss.get('GNSS_status', 'N/A')
                    if lat is not None and lon is not None:
                        msg_text += f"    Local GNSS - Lat: {lat:.6f}°, Lon: {lon:.6f}°, "
                    else:
                        msg_text += "    Local GNSS - Lat: N/A, Lon: N/A, "
                    msg_text += f"Sats: {sats}, Status: {gstat}\n"
                else:
                    msg_text += "    Local GNSS: N/A\n"
                
                local_board_gnss = decoded_data.get('LocalBoardGnssInfo')
                if local_gnss:
                    lat = local_board_gnss.get('longitude_deg')
                    lon = local_board_gnss.get('latitude_deg')
                    sats = local_board_gnss.get('sats_used', 'N/A')
                    gstat = local_board_gnss.get('GNSS_status', 'N/A')
                    if lat is not None and lon is not None:
                        msg_text += f"    Local BOARD GNSS - Lat: {lat:.6f}°, Lon: {lon:.6f}°, "
                    else:
                        msg_text += "    Local BOARD GNSS - Lat: N/A, Lon: N/A, "
                    msg_text += f"Sats: {sats}, Status: {gstat}\n"
                else:
                    msg_text += "    Local BOARD GNSS: N/A\n"

                # Remote LoRa
                remote_lora = decoded_data.get('RemoteLoraInfo')
                if remote_lora:
                    msg_text += f"    Remote LoRa - TX: {remote_lora.get('frames_tx', 'N/A')}, "
                    msg_text += f"RX: {remote_lora.get('frames_rx', 'N/A')}, "
                    msg_text += f"RSSI: {remote_lora.get('RSSI', 'N/A')} dBm, "
                    msg_text += f"SNR: {remote_lora.get('SNR', 'N/A')} dB\n"
                else:
                    msg_text += "    Remote LoRa: N/A\n"
                
                    # Local GNSS
                remote_local_gnss = decoded_data.get('RemoteGnssInfo')
                if local_gnss:
                    lat = remote_local_gnss.get('longitude_deg')
                    lon = remote_local_gnss.get('latitude_deg')
                    sats = remote_local_gnss.get('sats_used', 'N/A')
                    gstat = remote_local_gnss.get('GNSS_status', 'N/A')
                    if lat is not None and lon is not None:
                        msg_text += f"    REMOTE Local GNSS - Lat: {lat:.6f}°, Lon: {lon:.6f}°, "
                    else:
                        msg_text += " REMOTE  Local GNSS - Lat: N/A, Lon: N/A, "
                    msg_text += f"Sats: {sats}, Status: {gstat}\n"
                else:
                    msg_text += "  REMOTE Local GNSS: N/A\n"
                
                remote_local_board_gnss = decoded_data.get('RemoteBoardGnssInfo')
                if local_gnss:
                    lat = remote_local_board_gnss.get('longitude_deg')
                    lon = remote_local_board_gnss.get('latitude_deg')
                    sats = remote_local_board_gnss.get('sats_used', 'N/A')
                    gstat = remote_local_board_gnss.get('GNSS_status', 'N/A')
                    if lat is not None and lon is not None:
                        msg_text += f"    REMOTE Local BOARD GNSS - Lat: {lat:.6f}°, Lon: {lon:.6f}°, "
                    else:
                        msg_text += "    REMOTE Local BOARD GNSS - Lat: N/A, Lon: N/A, "
                    msg_text += f"Sats: {sats}, Status: {gstat}\n"
                else:
                    msg_text += "    REMOTE Local BOARD GNSS: N/A\n"

                
            elif message_type in ['GNSSFix', 'GNSSFix2'] and decoded_data:
                msg_text += f"    Lat: {decoded_data.get('latitude_deg', 'N/A'):.6f}, "
                msg_text += f"Lon: {decoded_data.get('longitude_deg', 'N/A'):.6f}, "
                msg_text += f"Alt: {decoded_data.get('altitude_m', 'N/A')}m, "
                msg_text += f"Sats: {decoded_data.get('sats_used', 'N/A')}\n"

            
            elif message_type == 'BatteryInfo' and decoded_data:
                msg_text += f"    Voltage: {decoded_data.get('voltage', 'N/A')}V, "
                msg_text += f"Current: {decoded_data.get('current', 'N/A')}A, "
                msg_text += f"Temperature: {decoded_data.get('temperature', 'N/A')}K, "
                msg_text += f"SOC: {decoded_data.get('state_of_charge_pct', 'N/A')}% "
                msg_text += f"status_flags: {decoded_data.get('status_flags', 'N/A')}% \n"




            elif message_type == 'CameraGimbalStatus' and decoded_data:
                msg_text += f"    Gimbal: {decoded_data.get('gimbal_id', 'N/A')}, "
                msg_text += f"Mode: {decoded_data.get('mode', 'N/A')}\n "


            elif message_type == 'DeviceTemperature' and decoded_data:
                msg_text += f"    Device ID: {decoded_data.get('device_id', 'N/A')}, "
                msg_text += f"Temp: {decoded_data.get('temperature', 'N/A')}K, "
                msg_text += f"Errors: {decoded_data.get('error_flags', 'N/A')}\n"

            elif message_type == 'StaticPressure' and decoded_data:
                 msg_text += f"static pressure: {decoded_data.get('static_pressure', 'N/A')}, "
                 msg_text += f"static pressure variance: {decoded_data.get('static_pressure_variance', 'N/A')} \n"

            elif message_type=='RawAirData' and  decoded_data:
                 msg_text += f" static pressure : {decoded_data.get('static_pressure', 'N/A')}, "
                 msg_text += f" differential pressure: {decoded_data.get('differential_pressure', 'N/A')}, "
                 msg_text += f" static pressure sensor temperature : {decoded_data.get('static_pressure_sensor_temperature', 'N/A')}, "
                 msg_text += f" differential pressure sensor temperature : {decoded_data.get('differential_pressure_sensor_temperature', 'N/A')}, "
                 msg_text += f" static air temperature : {decoded_data.get('static_air_temperature', 'N/A')}, "
                 msg_text += f"  pitot temperature: {decoded_data.get('pitot_temperature', 'N/A')} \n"

            elif message_type=='Sideslip' and  decoded_data:
                 msg_text += f" sideslip angle : {decoded_data.get('sideslip_angle', 'N/A')}, "
                 msg_text += f"  sideslip angle variance : {decoded_data.get('sideslip_angle_variance', 'N/A')} \n"

            elif message_type =='Angle of Attack' and  decoded_data:
                  msg_text += f"angle of attack : {decoded_data.get('angle_of_attack', 'N/A')}, "
                  msg_text += f"angle of attack variance : {decoded_data.get('angle_of_attack_variance', 'N/A')} \n"

            elif message_type =='Indicated Airspeed' and  decoded_data:
                  msg_text += f"indicated airspeed : {decoded_data.get('indicated_airspeed', 'N/A')}, "
                  msg_text += f"indicated airspeed variance: {decoded_data.get('indicated_airspeed_variance', 'N/A')} \n"

            elif message_type =='True Airspeed' and  decoded_data:
                msg_text += f"true airspeed: {decoded_data.get('true_airspeed', 'N/A')}, "
                msg_text += f"true airspeed variance: {decoded_data.get('true_airspeed_variance', 'N/A')} \n"
            elif message_type == 'RawIMU' and decoded_data:
                msg_text += f"    Accel: {decoded_data.get('accelerometer', 'N/A')}, "
                msg_text += f"Gyro: {decoded_data.get('gyroscope', 'N/A')}\n"

            elif message_type == 'MagneticFieldStrength' and decoded_data:
                msg_text += f"    magnetic_field: {decoded_data.get('magnetic_field', 'N/A')}\n "

            elif message_type == 'MagneticFieldStrength2' and decoded_data:
                msg_text += f"    magnetic field 2: {decoded_data.get('magnetic_field', 'N/A')}\n "
    
            elif message_type == 'AHRS_Solution' and decoded_data:
                msg_text += f"  orientation xyzw: {decoded_data.get('orientation_xyzw', 'N/A')}\n" 
            elif message_type == 'ActuatorStatus' and decoded_data:
                msg_text += f"  actuator id : {decoded_data.get('actuator_id', 'N/A')}   ,"
                msg_text += f"  actuator position : {decoded_data.get('position', 'N/A')}   ," 
                msg_text += f"  actuator force : {decoded_data.get('force', 'N/A')}   ," 
                msg_text += f"  actuator speed : {decoded_data.get('speed', 'N/A')} \n" 
            elif message_type =='Panic'  and decoded_data:
                msg_text += f"   reason text : {decoded_data.get('reason_text', 'N/A')}   ,"
                msg_text += f"  min messages  : {decoded_data.get('min_messages', 'N/A')}   ," 
                msg_text += f"  max_interval_ms : {decoded_data.get('max_interval_ms', 'N/A')} \n" 

            elif decoded_data:
                msg_text += f"    Data: {decoded_data}\n"
            else:
                msg_text += f"    (Raw data - type ID: {data_type_id})\n"
            color_tag = self.message_colors.get(message_type, "default")
            self.recv_text.config(state="normal")
            self.recv_text.insert(tk.END, msg_text, color_tag)
            self.recv_text.see(tk.END)
            self.recv_text.config(state="disabled")
            # self._recv_text.config(state="normal")
            # self._recv_text.insert(tk.END, msg_text, color_tag)
            # self._recv_text.see(tk.END)
            # self._recv_text.config(state="disabled")
            self.log_node_message(message)
            self.update_status_monitor(message)
        except Exception as e:
            self.log_message(f"Error displaying received message: {str(e)}")
    def update_status_monitor(self, message):
        """Update status monitor with received message"""
        try:
            if not hasattr(self, 'status_monitor') or not self.monitoring_active:
                return
                
            port = message.get('port', 'Unknown')
            decoded_data = message.get('decoded_data', {})
            source_node = message.get('source_node_id')
            
            # Get message type
            message_type = "Unknown"
            comm_module = self.comm_modules.get(port)
            if comm_module and hasattr(comm_module, 'message_handler'):
                data_type_id = message.get('data_type_id', 0)
                message_type = comm_module.message_handler.get_message_type_by_id(data_type_id) or f"ID:{data_type_id}"
            
            # Parse equipment status
            equipment_data = self.status_monitor.parse_equipment_status(decoded_data, message_type)
            
            if equipment_data:
                # Update status monitor
                self.status_monitor.update_status(port, message_type, equipment_data)
                
                # Update GUI display
                if hasattr(self, 'status_monitor_gui'):
                    monitored_data = self.status_monitor.get_monitored_equipment(port)
                    if monitored_data:
                        # Update the GUI in the main thread
                        self.root.after(0, lambda p=port, d=monitored_data: 
                                    self.status_monitor_gui.update_status_display(p, d))
                        
        except Exception as e:
            self.log_message(f"Error updating status monitor: {e}")
    def on_packet_type_changed(self, event=None):
        for widget in self.param_frame.winfo_children():
            widget.destroy()
        packet_type = self.packet_type_var.get()
        row = 0
        if packet_type in ["Get Node Info",  "Restart Node"]:
            ttk.Label(self.param_frame, text="Target Node ID:").grid(row=row, column=0, sticky="w")
            self.target_node_id_var = tk.StringVar(value="127")
            ttk.Entry(self.param_frame, textvariable=self.target_node_id_var, width=10).grid(row=row, column=1, padx=5)

        elif packet_type == "Node Status (Broadcast)":
            ttk.Label(self.param_frame, text="Uptime (sec):").grid(row=row, column=0, sticky="w")
            self.uptime_var = tk.StringVar(value="0")
            ttk.Entry(self.param_frame, textvariable=self.uptime_var, width=10).grid(row=row, column=1, padx=5)
            ttk.Label(self.param_frame, text="Health:").grid(row=row, column=2, sticky="w")
            self.health_var = tk.StringVar(value="0")
            health_combo = ttk.Combobox(self.param_frame, textvariable=self.health_var, width=8)
            health_combo['values'] = ["0 - OK", "1 - WARNING", "2 - ERROR", "3 - CRITICAL"]
            health_combo.grid(row=row, column=3, padx=5)
            ttk.Label(self.param_frame, text="Mode:").grid(row=row, column=4, sticky="w")
            self.mode_var = tk.StringVar(value="3")
            mode_combo = ttk.Combobox(self.param_frame, textvariable=self.mode_var, width=12)
            mode_combo['values'] = ["0 - OPERATIONAL", "1 - INITIALIZATION", "2 - MAINTENANCE", "3 - SOFTWARE_UPDATE", "4 - OFFLINE"]
            mode_combo.grid(row=row, column=5, padx=5)
        elif packet_type == "Power Circuit Status":
            ttk.Label(self.param_frame, text="Circuit ID:").grid(row=0, column=0, sticky="w")
            self.circuit_id_var = tk.StringVar(value="7420")
            circuit_combo = ttk.Combobox(self.param_frame, textvariable=self.circuit_id_var, width=10)
            circuit_combo['values'] = ["7420", "3720", "3320", "4830"]
            circuit_combo.grid(row=0, column=1, padx=5)
            ttk.Label(self.param_frame, text="Voltage (V):").grid(row=0, column=2, sticky="w")
            self.voltage_var = tk.StringVar(value="12.6")
            ttk.Entry(self.param_frame, textvariable=self.voltage_var, width=10).grid(row=0, column=3, padx=5)
            ttk.Label(self.param_frame, text="Current (A):").grid(row=0, column=4, sticky="w")
            self.current_var = tk.StringVar(value="0.5")
            ttk.Entry(self.param_frame, textvariable=self.current_var, width=10).grid(row=0, column=5, padx=5)

        elif packet_type in ["GNSS Fix", "GNSS Fix2"]:
            ttk.Label(self.param_frame, text="Latitude:").grid(row=row, column=0, sticky="w")
            self.latitude_var = tk.StringVar(value="37.7749")
            ttk.Entry(self.param_frame, textvariable=self.latitude_var, width=12).grid(row=row, column=1, padx=5)
            ttk.Label(self.param_frame, text="Longitude:").grid(row=row, column=2, sticky="w")
            self.longitude_var = tk.StringVar(value="-122.4194")
            ttk.Entry(self.param_frame, textvariable=self.longitude_var, width=12).grid(row=row, column=3, padx=5)
            ttk.Label(self.param_frame, text="Altitude:").grid(row=row, column=4, sticky="w")
            self.altitude_var = tk.StringVar(value="10.0")
            ttk.Entry(self.param_frame, textvariable=self.altitude_var, width=8).grid(row=row, column=5, padx=5)
            ttk.Label(self.param_frame, text="Satellites:").grid(row=row, column=6, sticky="w")
            self.sats_var = tk.StringVar(value="8")
            ttk.Entry(self.param_frame, textvariable=self.sats_var, width=6).grid(row=row, column=7, padx=5)

        elif packet_type == "Battery Info":
            ttk.Label(self.param_frame, text="Voltage:").grid(row=row, column=0, sticky="w")
            self.batt_voltage_var = tk.StringVar(value="12.6")
            ttk.Entry(self.param_frame, textvariable=self.batt_voltage_var, width=8).grid(row=row, column=1, padx=5)
            ttk.Label(self.param_frame, text="Current:").grid(row=row, column=2, sticky="w")
            self.batt_current_var = tk.StringVar(value="2.1")
            ttk.Entry(self.param_frame, textvariable=self.batt_current_var, width=8).grid(row=row, column=3, padx=5)
            ttk.Label(self.param_frame, text="Temperature:").grid(row=row, column=4, sticky="w")
            self.batt_temp_var = tk.StringVar(value="300.0")
            ttk.Entry(self.param_frame, textvariable=self.batt_temp_var, width=8).grid(row=row, column=5, padx=5)
            ttk.Label(self.param_frame, text="SOC %:").grid(row=row, column=6, sticky="w")
            self.batt_soc_var = tk.StringVar(value="85")
            ttk.Entry(self.param_frame, textvariable=self.batt_soc_var, width=6).grid(row=row, column=7, padx=5)
        elif packet_type == "Camera Gimbal Status":
            ttk.Label(self.param_frame, text="Gimbal ID:").grid(row=0, column=0, sticky="w")
            self.gimbal_id_var = tk.StringVar(value="1")
            ttk.Entry(self.param_frame, textvariable=self.gimbal_id_var, width=10).grid(row=0, column=1, padx=5)
            ttk.Label(self.param_frame, text="Mode:").grid(row=0, column=2, sticky="w")
            self.gimbal_mode_var = tk.StringVar(value="0")
            mode_combo = ttk.Combobox(self.param_frame, textvariable=self.gimbal_mode_var, width=10)
            mode_combo['values'] = ["0", "1", "2" , "3"]
            mode_combo.grid(row=0, column=3, padx=5)      

        # elif packet_type == "Camera Gimbal GEO POI Command":
        #     ttk.Label(self.param_frame, text="Gimbal ID:").grid(row=0, column=0, sticky="w")
        #     self.geopoi_gimbal_id_var = tk.StringVar(value="1")
        #     ttk.Entry(self.param_frame, textvariable=self.geopoi_gimbal_id_var, width=10).grid(row=0, column=1, padx=5)
        #     ttk.Label(self.param_frame, text="Latitude (deg):").grid(row=0, column=2, sticky="w")
        #     self.geopoi_lat_var = tk.StringVar(value="37.7749")
        #     ttk.Entry(self.param_frame, textvariable=self.geopoi_lat_var, width=15).grid(row=0, column=3, padx=5)
        #     ttk.Label(self.param_frame, text="Longitude (deg):").grid(row=0, column=4, sticky="w")
        #     self.geopoi_lon_var = tk.StringVar(value="-122.4194")
        #     ttk.Entry(self.param_frame, textvariable=self.geopoi_lon_var, width=15).grid(row=0, column=5, padx=5)
        #     ttk.Label(self.param_frame, text="Altitude (m):").grid(row=0, column=6, sticky="w")
        #     self.geopoi_alt_var = tk.StringVar(value="100")
        #     ttk.Entry(self.param_frame, textvariable=self.geopoi_alt_var, width=10).grid(row=0, column=7, padx=5)
        #     ttk.Label(self.param_frame, text="Command:").grid(row=0, column=8, sticky="w")
           
        elif packet_type == "Static Temperature":
            ttk.Label(self.param_frame, text="Temperature (K):").grid(row=0, column=0, sticky="w")
            self.static_temp_var = tk.StringVar(value="288.15")
            ttk.Entry(self.param_frame, textvariable=self.static_temp_var, width=10).grid(row=0, column=1, padx=5)

        elif packet_type == "Device Temperature":
            ttk.Label(self.param_frame, text="Temperature (K):").grid(row=0, column=0, sticky="w")
            self.device_temp_var = tk.StringVar(value="288.15")
            ttk.Entry(self.param_frame, textvariable=self.device_temp_var, width=10).grid(row=0, column=1, padx=5)
        
        elif packet_type == "Static Pressure":
            ttk.Label(self.param_frame, text="Pressure (Pa):").grid(row=0, column=0, sticky="w")
            self.static_pressure_var = tk.StringVar(value="101325")
            ttk.Entry(self.param_frame, textvariable=self.static_pressure_var, width=10).grid(row=0, column=1, padx=5)
            
        elif packet_type == "RawAirData":
            ttk.Label(self.param_frame, text="Static Pressure (Pa):").grid(row=0, column=0, sticky="w")
            self.raw_static_pressure_var = tk.StringVar(value="101325")
            ttk.Entry(self.param_frame, textvariable=self.raw_static_pressure_var, width=10).grid(row=0, column=1, padx=5)
            ttk.Label(self.param_frame, text="Diff Pressure (Pa):").grid(row=0, column=2, sticky="w")
            self.raw_diff_pressure_var = tk.StringVar(value="100")
            ttk.Entry(self.param_frame, textvariable=self.raw_diff_pressure_var, width=10).grid(row=0, column=3, padx=5)
            ttk.Label(self.param_frame, text="Static Temp (K):").grid(row=0, column=4, sticky="w")
            self.raw_static_temp_var = tk.StringVar(value="288.15")
            ttk.Entry(self.param_frame, textvariable=self.raw_static_temp_var, width=10).grid(row=0, column=5, padx=5)

            ttk.Label(self.param_frame, text="differential_pressure_sensor_temp(K):").grid(row=0, column=6, sticky="w")
            self.raw_static_differential_pressure_sensor_temp_var = tk.StringVar(value="288.15")
            ttk.Entry(self.param_frame, textvariable=self.raw_static_differential_pressure_sensor_temp_var, width=10).grid(row=0, column=7, padx=5)
           
            ttk.Label(self.param_frame, text="static_air_temp(K):").grid(row=0, column=8, sticky="w")
            self.raw_static_air_temp_var = tk.StringVar(value="288.15")
            ttk.Entry(self.param_frame, textvariable=self.raw_static_air_temp_var, width=10).grid(row=0, column=9, padx=5)

            ttk.Label(self.param_frame, text="pitot_temp(K):").grid(row=0, column=10  , sticky="w")
            self.raw_static_pitot_temp_var = tk.StringVar(value="288.15")
            ttk.Entry(self.param_frame, textvariable=self.raw_static_pitot_temp_var, width=10).grid(row=0, column=11, padx=5)


        elif packet_type == "Sideslip":
            ttk.Label(self.param_frame, text="Sideslip Angle (rad):").grid(row=0, column=0, sticky="w")
            self.sideslip_angle_var = tk.StringVar(value="0.0")
            ttk.Entry(self.param_frame, textvariable=self.sideslip_angle_var, width=10).grid(row=0, column=1, padx=5)
            
        elif packet_type == "Angle of Attack":
            ttk.Label(self.param_frame, text="AOA (rad):").grid(row=0, column=0, sticky="w")
            self.aoa_angle_var = tk.StringVar(value="0.0")
            ttk.Entry(self.param_frame, textvariable=self.aoa_angle_var, width=10).grid(row=0, column=1, padx=5)
            
        elif packet_type == "Indicated Airspeed":
            ttk.Label(self.param_frame, text="IAS (m/s):").grid(row=0, column=0, sticky="w")
            self.ias_var = tk.StringVar(value="25.0")
            ttk.Entry(self.param_frame, textvariable=self.ias_var, width=10).grid(row=0, column=1, padx=5)
            
        elif packet_type == "True Airspeed":
            ttk.Label(self.param_frame, text="TAS (m/s):").grid(row=0, column=0, sticky="w")
            self.tas_var = tk.StringVar(value="25.0")
            ttk.Entry(self.param_frame, textvariable=self.tas_var, width=10).grid(row=0, column=1, padx=5)
            
        elif packet_type == "Raw IMU":
            ttk.Label(self.param_frame, text="Accel X (m/s²):").grid(row=0, column=0, sticky="w")
            self.accel_x_var = tk.StringVar(value="0.0")
            ttk.Entry(self.param_frame, textvariable=self.accel_x_var, width=10).grid(row=0, column=1, padx=5)
            
            ttk.Label(self.param_frame, text="Accel Y (m/s²):").grid(row=0, column=2, sticky="w")
            self.accel_y_var = tk.StringVar(value="0.0")
            ttk.Entry(self.param_frame, textvariable=self.accel_y_var, width=10).grid(row=0, column=3, padx=5)
            
            ttk.Label(self.param_frame, text="Accel Z (m/s²):").grid(row=0, column=4, sticky="w")
            self.accel_z_var = tk.StringVar(value="9.8")
            ttk.Entry(self.param_frame, textvariable=self.accel_z_var, width=10).grid(row=0, column=5, padx=5)
            
            ttk.Label(self.param_frame, text="Gyro X (rad/s):").grid(row=0, column=6, sticky="w")
            self.gyro_x_var = tk.StringVar(value="0.0")
            ttk.Entry(self.param_frame, textvariable=self.gyro_x_var, width=10).grid(row=0, column=7, padx=5)
            
            ttk.Label(self.param_frame, text="Gyro Y (rad/s):").grid(row=0, column=8, sticky="w")
            self.gyro_y_var = tk.StringVar(value="0.0")
            ttk.Entry(self.param_frame, textvariable=self.gyro_y_var, width=10).grid(row=0, column=9,sticky="w")

            ttk.Label(self.param_frame, text="Gyro Z (rad/s):").grid(row=0, column=10, sticky="w")
            self.gyro_z_var = tk.StringVar(value="0.0")
            ttk.Entry(self.param_frame, textvariable=self.gyro_z_var, width=10).grid(row=0, column=11, padx=5)
            
        elif packet_type == "Magnetic Field Strength":
            ttk.Label(self.param_frame, text="Mag X (gauss):").grid(row=0, column=0, sticky="w")
            self.mag_x_var = tk.StringVar(value="0.2")
            ttk.Entry(self.param_frame, textvariable=self.mag_x_var, width=10).grid(row=0, column=1, padx=5)
            
            ttk.Label(self.param_frame, text="Mag Y (gauss):").grid(row=0, column=2, sticky="w")
            self.mag_y_var = tk.StringVar(value="0.1")
            ttk.Entry(self.param_frame, textvariable=self.mag_y_var, width=10).grid(row=0, column=3, padx=5)
            
            ttk.Label(self.param_frame, text="Mag Z (gauss):").grid(row=0, column=4, sticky="w")
            self.mag_z_var = tk.StringVar(value="0.5")
            ttk.Entry(self.param_frame, textvariable=self.mag_z_var, width=10).grid(row=0, column=5, padx=5)
            
        elif packet_type == "Magnetic Field Strength 2":
            ttk.Label(self.param_frame, text="Mag X (gauss):").grid(row=0, column=0, sticky="w")
            self.mag2_x_var = tk.StringVar(value="0.2")
            ttk.Entry(self.param_frame, textvariable=self.mag2_x_var, width=10).grid(row=0, column=1, padx=5)
            
            ttk.Label(self.param_frame, text="Mag Y (gauss):").grid(row=0, column=2, sticky="w")
            self.mag2_y_var = tk.StringVar(value="0.1")
            ttk.Entry(self.param_frame, textvariable=self.mag2_y_var, width=10).grid(row=0, column=3, padx=5)
            
            ttk.Label(self.param_frame, text="Mag Z (gauss):").grid(row=0, column=4, sticky="w")
            self.mag2_z_var = tk.StringVar(value="0.5")
            ttk.Entry(self.param_frame, textvariable=self.mag2_z_var, width=10).grid(row=0, column=5, padx=5)
            
        elif packet_type == "AHRS Solution":
            ttk.Label(self.param_frame, text="Quat W:").grid(row=0, column=0, sticky="w")
            self.quat_w_var = tk.StringVar(value="1.0")
            ttk.Entry(self.param_frame, textvariable=self.quat_w_var, width=10).grid(row=0, column=1, padx=5)
            
            ttk.Label(self.param_frame, text="Quat X:").grid(row=0, column=2, sticky="w")
            self.quat_x_var = tk.StringVar(value="0.0")
            ttk.Entry(self.param_frame, textvariable=self.quat_x_var, width=10).grid(row=0, column=3, padx=5)
            
            ttk.Label(self.param_frame, text="Quat Y:").grid(row=0, column=4, sticky="w")
            self.quat_y_var = tk.StringVar(value="0.0")
            ttk.Entry(self.param_frame, textvariable=self.quat_y_var, width=10).grid(row=0, column=5, padx=5)
            
            ttk.Label(self.param_frame, text="Quat Z:").grid(row=0, column=6, sticky="w")
            self.quat_z_var = tk.StringVar(value="0.0")
            ttk.Entry(self.param_frame, textvariable=self.quat_z_var, width=10).grid(row=0, column=7, padx=5)
            
        elif packet_type == "Actuator Status":
            ttk.Label(self.param_frame, text="Actuator ID:").grid(row=0, column=0, sticky="w")
            self.actuator_id_var = tk.StringVar(value="1")
            ttk.Entry(self.param_frame, textvariable=self.actuator_id_var, width=10).grid(row=0, column=1, padx=5)
            
            ttk.Label(self.param_frame, text="Position:").grid(row=0, column=2, sticky="w")
            self.actuator_pos_var = tk.StringVar(value="0.5")
            ttk.Entry(self.param_frame, textvariable=self.actuator_pos_var, width=10).grid(row=0, column=3, padx=5)
            
            ttk.Label(self.param_frame, text="Force:").grid(row=0, column=4, sticky="w")
            self.actuator_force_var = tk.StringVar(value="10.0")
            ttk.Entry(self.param_frame, textvariable=self.actuator_force_var, width=10).grid(row=0, column=5, padx=5)
            
            ttk.Label(self.param_frame, text="Speed:").grid(row=0, column=6, sticky="w")
            self.actuator_speed_var = tk.StringVar(value="1.0")
            ttk.Entry(self.param_frame, textvariable=self.actuator_speed_var, width=10).grid(row=0, column=7, padx=5)
        elif packet_type == "Panic":
            ttk.Label(self.param_frame, text="reason_text:").grid(row=0, column=0, sticky="w")
            self.reason_text_var = tk.StringVar(value="251")
            ttk.Entry(self.param_frame, textvariable=self.reason_text_var, width=100).grid(row=0, column=1, padx=5)  
    def broadcast_packet(self):
        port = self.packet_port_var.get()
        if not port or port not in self.comm_modules:
            messagebox.showerror("Error", "Please select a valid port for broadcasting")
            return

        comm_module = self.comm_modules[port]
        packet_type = self.packet_type_var.get()
        send_mode = self.send_mode_var.get()

        # Map GUI names to internal periodic types
        gui_to_internal = {
            "Node Status (Broadcast)": "Node Status (Broadcast)",
            "Power Circuit Status": "Power Circuit Status",
            "Get Node Inf" : "Get Node Info",
            "GNSS Fix": "GNSS Fix",
            "GNSS Fix2": "GNSS Fix2",
            "Battery Info": "Battery Info",
            "Device Temperature":"Device Temperature" ,
            "Camera Gimbal Status": "Camera Gimbal Status",
            "Static Temperature":"Static Temperature",
            "Static Pressure" : "Static Pressure" , 
            "RawAirData" : "RawAirData" ,
            "Sideslip" :"Sideslip" , 
            "Angle of Attack":"AngleofAttack" ,
            "Indicated Airspeed" : "Indicated Airspeed",
             "True Airspeed" : "True Airspeed" ,
             "Raw IMU" : "Raw IMU",
            "Magnetic Field Strength" :"Magnetic Field Strength" ,
            "Magnetic Field Strength 2" :"Magnetic Field Strength 2" ,
            "AHRS Solution" :"AHRS Solution" ,
            "Actuator Status" : "Actuator Status",
            "Panic" : "Panic" ,
             }

        try:
            if packet_type == "Get Node Info":
                if send_mode == "periodic":
                    messagebox.showerror("Error", "Get Node Info cannot be sent periodically")
                    return
                target_node_id = int(self.target_node_id_var.get())
                success = comm_module.send_get_node_info_request(target_node_id)
                if success:
                    self.log_message(f"Sent GetNodeInfo request to node {target_node_id} via {port}")
                    if port in self.message_counters:
                        self.message_counters[port]['sent'] += 1
                    self.update_port_status()
                return
            elif packet_type == "Restart Node":
                if send_mode == "periodic":
                    messagebox.showerror("Error", "restart node cannot be sent periodically")
                    return
                target_node_id = int(self.target_node_id_var.get())
                success = comm_module.send_Restart_node_request(target_node_id)
                if success:
                    self.log_message(f"Sent Restartnode request to node {target_node_id} via {port}")
                    if port in self.message_counters:
                        self.message_counters[port]['sent'] += 1
                    self.update_port_status()
                return

            # Collect params
            params = {}
            if packet_type == "Node Status (Broadcast)":
                params['uptime_sec'] = int(self.uptime_var.get())
                params['health'] = int(self.health_var.get().split(" - ")[0])
                params['mode'] = int(self.mode_var.get().split(" - ")[0])
            elif packet_type == "Power Circuit Status":
                params['circuit_id'] = int(self.circuit_id_var.get())
                params['voltage'] = float(self.voltage_var.get())
                params['current'] = float(self.current_var.get())
            elif packet_type in ["GNSS Fix", "GNSS Fix2"]:
                params['latitude'] = float(self.latitude_var.get())
                params['longitude'] = float(self.longitude_var.get())
                params['altitude'] = float(self.altitude_var.get())
                params['sats_used'] = int(self.sats_var.get())
            elif packet_type == "Battery Info":
                params['voltage'] = float(self.batt_voltage_var.get())
                params['current'] = float(self.batt_current_var.get())
                params['temperature'] = float(self.batt_temp_var.get())
                params['state_of_charge_pct'] = float(self.batt_soc_var.get())
            elif packet_type =="Device Temperature":
                params['temperature']=float(self.device_temp_var.get())
            elif packet_type =="Camera Gimbal Status":
                params['gimbal_id'] = int(self.gimbal_id_var.get())
                params['mode'] = int(self.gimbal_mode_var.get())
            elif packet_type =='Static Temperature':
                 params['temperature']=float(self.static_temp_var.get())
            elif packet_type =="Static Pressure":
                  params['pressure']=float(self.static_pressure_var.get())
            elif packet_type == "RawAirData":
                 params['static_pressure']=float(self.raw_static_pressure_var.get())
                 params['diff_pressure']=float(self.raw_diff_pressure_var.get())
                 params['static_temp']=float(self.raw_static_temp_var.get())
                 params['differential_pressure_sensor_temp']=float(self.raw_static_differential_pressure_sensor_temp_var.get())
                 params['static_air_temp']=float(self.raw_static_air_temp_var.get())
                 params['pitot_temp']=float(self.raw_static_pitot_temp_var.get())
            elif packet_type =="Sideslip":
                 params['sideslip_angle']=float(self.sideslip_angle_var.get())
            elif packet_type =="Angle of Attack":
                 params['aoa_angle']=float(self.aoa_angle_var.get())  
            elif packet_type =="Indicated Airspeed":
                 params['ias']=float(self.ias_var.get())  
            elif packet_type =="True Airspeed":
                 params['tas']=float(self.tas_var.get())  
            elif packet_type == "Raw IMU":
                 params['accel_x']=float(self.accel_x_var.get()) 
                 params['accel_y']=float(self.accel_y_var.get()) 
                 params['accel_z']=float(self.accel_z_var.get()) 
                 params['gyro_x']=float(self.gyro_x_var.get()) 
                 params['gyro_y']=float(self.gyro_y_var.get()) 
                 params['gyro_z']=float(self.gyro_z_var.get()) 
            elif packet_type == "Magnetic Field Strength":
                 params['mag_x']=float(self.mag_x_var.get())
                 params['mag_y']=float(self.mag_y_var.get()) 
                 params['mag_z']=float(self.mag_z_var.get()) 
            elif packet_type == "Magnetic Field Strength 2":
                 params['mag2_x']=float(self.mag2_x_var.get())
                 params['mag2_y']=float(self.mag2_y_var.get()) 
                 params['mag2_z']=float(self.mag2_z_var.get()) 
            elif packet_type == "AHRS Solution":
                 params['quat_w']=float(self.quat_w_var.get())
                 params['quat_x']=float(self.quat_x_var.get())
                 params['quat_y']=float(self.quat_y_var.get())
            elif packet_type == "Actuator Status":
                 params['actuator_id']=int(self.actuator_id_var.get())
                 params['actuator_pos']=float(self.actuator_pos_var.get())
                 params['actuator_force']=float(self.actuator_force_var.get())
                 params['actuator_speed']=float(self.actuator_speed_var.get())
            elif packet_type == "Panic":
                 params['reason_text']=self.reason_text_var.get()
            internal_type = gui_to_internal.get(packet_type)
            if not internal_type:
                messagebox.showerror("Error", f"Periodic broadcast not supported for '{packet_type}'")
                return

            if send_mode == "once":
                success = False
                if packet_type == "Node Status (Broadcast)":
                     success = comm_module.send_node_status_broadcast(**{k: v for k, v in params.items() if k in ['uptime_sec', 'health', 'mode']})
                elif packet_type == "Power Circuit Status":
                     success = comm_module.broadcast_power_circuit_status(params['circuit_id'], params['voltage'], params['current'])
                elif packet_type == "GNSS Fix":
                     success = comm_module.broadcast_gnss_fix(params['latitude'], params['longitude'], params['altitude'], params['sats_used'])
                elif packet_type == "GNSS Fix2":
                     success = comm_module.broadcast_gnss_fix2(params['latitude'], params['longitude'], params['altitude'], params['sats_used'])
                elif packet_type == "Battery Info":
                     success = comm_module.broadcast_battery_info(params['voltage'], params['current'], params['temperature'], params['state_of_charge_pct'] )
                elif packet_type == "Device Temperature":
                     success = comm_module.broadcast_device_temperature( params['temperature'])
                elif packet_type =="Camera Gimbal Status":
                     success = comm_module.broadcast_camera_gimbal_status(params['gimbal_id'], params['mode'])
                elif packet_type =='Static Temperature':
                     success = comm_module.broadcast_static_temperature( params['temperature'])
                elif packet_type =="Static Pressure":
                     success = comm_module.broadcast_static_pressure( params['pressure'])
                elif packet_type =="RawAirData":
                     success =comm_module.broadcast_raw_air_data( params['static_pressure'] , params['diff_pressure'] , params['static_temp'] , params['differential_pressure_sensor_temp'] , params['static_air_temp'] , params['pitot_temp'])
                elif packet_type =="Sideslip":
                     success =comm_module.broadcast_sideslip (params['sideslip_angle'])
                elif packet_type =="Angle of Attack":
                     success =comm_module.broadcast_angle_of_attack (params['aoa_angle'])
                elif packet_type =="Indicated Airspeed":
                     success =comm_module.broadcast_indicated_airspeed (params['ias'])
                elif packet_type =="True Airspeed":
                      success =comm_module.broadcast_true_airspeed (params['tas'])
                elif packet_type == "Raw IMU":
                     accel = [ params['accel_x'] , params['accel_y'] , params['accel_z']]
                     gyro  = [ params['gyro_x']  , params['gyro_y']  , params['gyro_z'] ]
                     success =comm_module.broadcast_raw_imu(accel, gyro)
                elif packet_type == "Magnetic Field Strength":
                     mag_field=[params['mag_x'] ,  params['mag_y'] ,params['mag_z']]
                     success =comm_module.broadcast_magnetic_field_strength(mag_field)
                elif packet_type == "Magnetic Field Strength 2":
                     mag_field2=[params['mag2_x'] ,  params['mag2_y'] ,params['mag2_z']]
                     success =comm_module.broadcast_magnetic_field_strength2(mag_field2)
                elif packet_type == "AHRS Solution":
                     orientation = [ params['quat_x'] , params['quat_y'] , params['quat_z'] ,params['quat_w'] ]
                     success =comm_module.broadcast_ahrs_solution(orientation)
                elif packet_type == "Actuator Status":
                     success =comm_module.broadcast_actuator_status( params['actuator_id'],  params['actuator_pos'], params['actuator_force'] , params['actuator_speed'] )
                elif packet_type == "Panic":
                     success =comm_module.broadcast_panic(params['reason_text'])
                
                if success:
                    self.log_message(f"Sent {packet_type} once via {port} (Node ID: {comm_module.node_id})")
                    if port in self.message_counters:
                        self.message_counters[port]['sent'] += 1
                    self.update_port_status()
                else:
                    self.log_message(f"Failed to send {packet_type} via {port}")

            elif send_mode == "periodic":
                self.stop_periodic_btn.config(state="normal")
                try:
                    interval = float(self.periodic_interval_var.get())
                    if interval <= 0:
                        raise ValueError("Interval must be > 0")
                except ValueError as e:
                    messagebox.showerror("Invalid Input", f"Invalid interval: {e}")
                    return

                comm_module.stop_periodic_broadcast()
                comm_module.start_periodic_broadcast(internal_type, interval=interval, **params)
                self.log_message(f"Started periodic '{packet_type}' every {interval}s on {port}")

        except Exception as e:
            error_msg = f"Error sending packet via {port}: {str(e)}"
            self.log_message(error_msg)
            messagebox.showerror("Send Error", error_msg)

    # Legacy continuous broadcast (optional)
    def start_static_broadcast(self):
        port = self.broadcast_port_var.get()
        if not port or port not in self.comm_modules:
            messagebox.showerror("Error", "Please select a valid port for broadcasting")
            return
        if port in self.broadcast_threads and self.broadcast_threads[port].is_alive():
            messagebox.showinfo("Info", f"Broadcast already running on port {port}")
            return
        self.is_broadcasting[port] = True
        self.broadcast_threads[port] = threading.Thread(target=self._broadcast_worker, args=(port,), daemon=True)
        self.broadcast_threads[port].start()
        self.log_message(f"Started continuous broadcasting on port {port}")
        self.broadcast_btn.config(state="disabled")
        self.stop_broadcast_btn.config(state="normal")

    def stop_periodic_broadcast(self):
        port = self.packet_port_var.get()
        if not port or port not in self.comm_modules:
            return
        comm_module = self.comm_modules[port]
        comm_module.stop_periodic_broadcast()
        self.log_message(f"Stopped periodic broadcast on {port}")
        self.stop_periodic_btn.config(state="disabled")
    def stop_static_broadcast(self):
        port = self.broadcast_port_var.get()
        if port in self.is_broadcasting:
            self.is_broadcasting[port] = False
            self.log_message(f"Stopped continuous broadcasting on port {port}")
            self.broadcast_btn.config(state="normal")
            self.stop_broadcast_btn.config(state="disabled")

    def _broadcast_worker(self, port):
        comm_module = self.comm_modules.get(port)
        if not comm_module:
            return
        uptime = 0
        while self.is_broadcasting.get(port, False) and comm_module.running:
            try:
                comm_module.send_node_status_broadcast(uptime, 0, 3)
                if port in self.message_counters:
                    self.message_counters[port]['sent'] += 1
                uptime += 1
                time.sleep(1.0)
            except Exception as e:
                self.log_message(f"Continuous broadcast error on {port}: {e}")
                break

    def log_message(self, message, level=logging.INFO):
        timestamp = time.strftime("%H:%M:%S")
        log_text = f"[{timestamp}] {message}\n"
        self.log_text.config(state="normal")
        self.log_text.insert(tk.END, log_text)
        self.log_text.see(tk.END)
        self.log_text.config(state="disabled")
        self.logger_instance.log_app_event(message, level=level)

    def clear_received_messages(self):
        self.recv_text.config(state="normal")
        self.recv_text.delete(1.0, tk.END)
        self.recv_text.config(state="disabled")
        # self._recv_text.config(state="normal")
        # self._recv_text.delete(1.0, tk.END)
        # self._recv_text.config(state="disabled")

    def select_all_filters(self):
        for var in self.display_filters.values():
            var.set(True)

    def clear_all_filters(self):
        for var in self.display_filters.values():
            var.set(False)

    def on_close(self):
        self.disconnect_all()
        # if hasattr(self, '_recv_window') and self._recv_window.winfo_exists():
        #     self._recv_window.destroy()
        if hasattr(self, 'node_logging_frame'):
            self.node_logging_frame.close_all_logs()
        
    def select_all_ports(self):
        for var in self.port_filters.values():
            var.set(True)

    def clear_all_ports(self):
        for var in self.port_filters.values():
            var.set(False)
    
    def is_node_id_in_use(self, node_id, exclude_port=None):
        """
        Check if the given Node ID is already used by any connected port.
        :param node_id: int, the Node ID to check
        :param exclude_port: str, optional port to exclude (e.g., during reconnect)
        :return: bool
        """
        for port, comm_module in self.comm_modules.items():
            if port == exclude_port:
                continue
            if hasattr(comm_module, 'node_id') and comm_module.node_id == node_id:
                return True
        return False
    def scan_for_nodes(self):
        """Scan the CAN bus for active nodes by sending GetNodeInfo requests."""
        port = self.packet_port_var.get()
        if not port or port not in self.comm_modules:
            messagebox.showerror("Error", "Please select a valid port")
            return 
        comm_module = self.comm_modules[port]
        self.log_message(f"Scanning for nodes on {port}...")

        # Start the scanning thread
        threading.Thread(target=self._node_scanner_worker, args=(comm_module,), daemon=True).start()

    def _node_scanner_worker(self, comm_module):
        """Worker thread for scanning nodes"""
        for node_id in range(1, 128):  # Scan all possible node IDs
            try:
                success = comm_module.send_get_node_info_request(node_id)
                if success:
                    self.log_message(f"Sent GetNodeInfo request to node {node_id}")
                    time.sleep(0.05)  # Short delay between requests
            except Exception as e:
                self.log_message(f"Error scanning node {node_id}: {e}")
        
        self.log_message("Node scan complete.")

def main():
    root = tk.Tk()
    app = MultiPortDroneCANGUI(root)
    def on_closing():
        app.disconnect_all()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()

def _ensure_single_instance():
    import sys
    # Only enforce single instance when running as a frozen executable (PyInstaller)
    if not getattr(sys, 'frozen', False):
        return
    import ctypes
    # Create a named mutex to ensure single instance of the GUI
    mutex = ctypes.windll.kernel32.CreateMutexW(None, True, "DroneCAN_GUI_Mutex")
    # ERROR_ALREADY_EXISTS = 183
    last_error = ctypes.windll.kernel32.GetLastError()
    if last_error == 183:
        # Another instance is already running; exit silently
        sys.exit(0)

if __name__ == "__main__":
    freeze_support()
    _ensure_single_instance()
    main()

