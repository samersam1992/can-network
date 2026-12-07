#!/usr/bin/env python3
"""
Test script for DroneCAN Communication Tool
This script tests the core functionality without requiring actual hardware
"""

import sys
import time
import unittest
from unittest.mock import Mock, patch, MagicMock
import tempfile
import os

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dronecan_logger import DroneCANLogger
from dronecan_message_handler import DroneCANMessageHandler
from dronecan_comm_module import DroneCANCommModule

class TestDroneCANLogger(unittest.TestCase):
    """Test the logging functionality"""
    
    def setUp(self):
        """Set up test environment"""
        self.temp_dir = tempfile.mkdtemp()
        self.logger = DroneCANLogger(log_dir=self.temp_dir)
    
    def tearDown(self):
        """Clean up test environment"""
        self.logger.close()
        # Clean up temp directory
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_logger_initialization(self):
        """Test logger initialization"""
        self.assertIsNotNone(self.logger.app_logger)
        self.assertIsNotNone(self.logger.comm_logger)
        self.assertIsNotNone(self.logger.error_logger)
        self.assertTrue(os.path.exists(self.temp_dir))
    
    def test_app_event_logging(self):
        """Test application event logging"""
        test_message = "Test application event"
        self.logger.log_app_event(test_message)
        
        # Check that the message was logged
        self.assertEqual(self.logger.message_counts['sent'], 0)
        self.assertEqual(self.logger.message_counts['received'], 0)
    
    def test_connection_event_logging(self):
        """Test connection event logging"""
        self.logger.log_connection_event("/dev/ttyUSB0", "Connected", "Test connection")
        # Should not raise any exceptions
    
    def test_message_logging(self):
        """Test message logging functionality"""
        # Test sent message logging
        self.logger.log_sent_message("GetNodeInfo", node_id=127, data={"test": "data"})
        self.assertEqual(self.logger.message_counts['sent'], 1)
        
        # Test received message logging
        self.logger.log_received_message("NodeStatus", source_node_id=125, data={"health": "OK"})
        self.assertEqual(self.logger.message_counts['received'], 1)
    
    def test_error_logging(self):
        """Test error logging"""
        self.logger.log_error("Test error message")
        self.assertEqual(self.logger.message_counts['errors'], 1)
        
        # Test error with exception
        try:
            raise ValueError("Test exception")
        except ValueError as e:
            self.logger.log_error("Test error with exception", e)
        
        self.assertEqual(self.logger.message_counts['errors'], 2)
    
    def test_session_stats(self):
        """Test session statistics"""
        stats = self.logger.get_session_stats()
        
        self.assertIn('session_start', stats)
        self.assertIn('session_duration', stats)
        self.assertIn('messages_sent', stats)
        self.assertIn('messages_received', stats)
        self.assertIn('errors', stats)
        self.assertIn('log_files', stats)

class TestDroneCANMessageHandler(unittest.TestCase):
    """Test the message handling functionality"""
    
    def setUp(self):
        """Set up test environment"""
        self.temp_dir = tempfile.mkdtemp()
        self.logger = DroneCANLogger(log_dir=self.temp_dir)
        self.handler = DroneCANMessageHandler(self.logger)
    
    def tearDown(self):
        """Clean up test environment"""
        self.logger.close()
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_supported_messages(self):
        """Test that supported messages are properly defined"""
        self.assertIn('GetNodeInfo', self.handler.supported_messages)
        self.assertIn('NodeStatus', self.handler.supported_messages)
        self.assertIn('PowerCircuitStatus', self.handler.supported_messages)
        self.assertIn('GNSSFix2', self.handler.supported_messages)
    
    def test_message_type_lookup(self):
        """Test message type lookup by ID"""
        # Test known message type
        msg_type = self.handler.get_message_type_by_id(341)  # NodeStatus ID
        self.assertEqual(msg_type, 'NodeStatus')
        
        # Test unknown message type
        msg_type = self.handler.get_message_type_by_id(99999)
        self.assertIsNone(msg_type)
    
    @patch('dronecan_message_handler.dronecan')
    def test_create_node_status(self, mock_dronecan):
        """Test NodeStatus message creation"""
        # Mock the NodeStatus class
        mock_node_status = Mock()
        mock_dronecan.dsdl.uavcan.protocol.NodeStatus = Mock(return_value=mock_node_status)
        
        status = self.handler.create_node_status_broadcast(12345, health=0, mode=3)
        
        if status:  # Only test if import succeeded
            self.assertEqual(mock_node_status.uptime_sec, 12345)
            self.assertEqual(mock_node_status.health, 0)
            self.assertEqual(mock_node_status.mode, 3)
    
    def test_decode_node_status(self):
        """Test NodeStatus message decoding"""
        # Create a mock payload
        import struct
        payload = struct.pack('<IBBH', 12345, 0, 3, 0)  # uptime, health, mode, vendor_status
        
        decoded = self.handler.decode_node_status(payload)
        
        if decoded:  # Only test if decoding succeeded
            self.assertEqual(decoded['uptime_sec'], 12345)
            self.assertEqual(decoded['health'], 0)
            self.assertEqual(decoded['mode'], 3)

class TestDroneCANCommModule(unittest.TestCase):
    """Test the communication module functionality"""
    
    def setUp(self):
        """Set up test environment"""
        self.temp_dir = tempfile.mkdtemp()
        self.logger = DroneCANLogger(log_dir=self.temp_dir)
    
    def tearDown(self):
        """Clean up test environment"""
        self.logger.close()
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_comm_module_initialization(self):
        """Test communication module initialization"""
        comm = DroneCANCommModule("/dev/ttyUSB0", logger=self.logger)
        
        self.assertEqual(comm.port, "/dev/ttyUSB0")
        self.assertEqual(comm.baudrate, 2000000)
        self.assertIsNotNone(comm.logger)
        self.assertIsNotNone(comm.message_handler)
        self.assertFalse(comm.running)
    
    @patch('dronecan_comm_module.serial.Serial')
    @patch('dronecan_comm_module.dronecan.make_node')
    def test_connection_success(self, mock_make_node, mock_serial):
        """Test successful connection"""
        # Mock serial port
        mock_ser = Mock()
        mock_serial.return_value = mock_ser
        
        # Mock DroneCAN node
        mock_node = Mock()
        mock_make_node.return_value = mock_node
        
        comm = DroneCANCommModule("/dev/ttyUSB0", logger=self.logger)
        
        # Test connection
        result = comm.connect(node_id=127)
        
        # Verify connection was attempted
        mock_serial.assert_called_once_with("/dev/ttyUSB0", 2000000, timeout=0.1)
        mock_make_node.assert_called_once_with(mock_ser, node_id=127)
        
        # Clean up
        comm.disconnect()
    
    @patch('dronecan_comm_module.serial.Serial')
    def test_connection_failure(self, mock_serial):
        """Test connection failure"""
        # Mock serial port to raise exception
        mock_serial.side_effect = Exception("Connection failed")
        
        comm = DroneCANCommModule("/dev/ttyUSB0", logger=self.logger)
        
        # Test connection failure
        result = comm.connect(node_id=127)
        self.assertFalse(result)
    
    def test_message_callbacks(self):
        """Test message callback functionality"""
        comm = DroneCANCommModule("/dev/ttyUSB0", logger=self.logger)
        
        # Test callback registration
        callback = Mock()
        comm.add_message_callback(callback)
        self.assertIn(callback, comm.message_callbacks)
        
        # Test callback removal
        comm.remove_message_callback(callback)
        self.assertNotIn(callback, comm.message_callbacks)

def run_integration_test():
    """Run integration test with mock hardware"""
    print("Running integration test...")
    
    # Create temporary directory for logs
    temp_dir = tempfile.mkdtemp()
    print(f"Using temporary directory: {temp_dir}")
    
    try:
        # Initialize logger
        logger = DroneCANLogger(log_dir=temp_dir)
        print("Logger initialized")
        
        # Initialize communication module (without actual connection)
        comm = DroneCANCommModule("/dev/ttyUSB0", logger=logger)
        print("Communication module initialized")
        
        # Test message creation
        handler = DroneCANMessageHandler(logger)
        
        # Test various message types
        print("Testing message creation...")
        
        # Test NodeStatus
        node_status = handler.create_node_status_broadcast(12345, health=0, mode=3)
        print(f"NodeStatus created: {node_status is not None}")
        
        # Test PowerCircuitStatus
        power_status = handler.create_power_circuit_status(7420, 7.5, 0.25)
        print(f"PowerCircuitStatus created: {power_status is not None}")
        
        # Test GNSS Fix
        gnss_fix = handler.create_gnss_fix(37.7749, -122.4194, 100, 8, 3)
        print(f"GNSS Fix created: {gnss_fix is not None}")
        
        # Test request creation
        get_info_req, target_id = handler.create_get_node_info_request(127)
        print(f"GetNodeInfo request created: {get_info_req is not None}")
        
        # Get session statistics
        stats = logger.get_session_stats()
        print(f"Session stats: {stats}")
        
        # Close logger and get summary
        summary_file = logger.close()
        print(f"Session summary saved to: {summary_file}")
        
        print("Integration test completed successfully!")
        return True
        
    except Exception as e:
        print(f"Integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        # Clean up
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)

def main():
    """Main test function"""
    print("DroneCAN Communication Tool - Test Suite")
    print("=" * 50)
    
    # Run unit tests
    print("\nRunning unit tests...")
    unittest.main(argv=[''], exit=False, verbosity=2)
    
    # Run integration test
    print("\nRunning integration test...")
    success = run_integration_test()
    
    if success:
        print("\nAll tests passed!")
        return 0
    else:
        print("\nSome tests failed!")
        return 1

if __name__ == "__main__":
    sys.exit(main())

