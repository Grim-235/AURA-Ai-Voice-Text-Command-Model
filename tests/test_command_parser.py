"""
Tests for the command parser module.
"""

import pytest
from brain.command_parser import CommandParser, CommandType, ParsedCommand


class TestCommandParser:
    """Test cases for CommandParser."""
    
    @pytest.fixture
    def parser(self):
        return CommandParser()
    
    def test_parse_json_action(self, parser):
        """Test parsing JSON action response."""
        response = '''{
            "type": "action",
            "action": "open_application",
            "parameters": {"target": "chrome"},
            "explanation": "Opening Chrome browser"
        }'''
        
        result = parser.parse(response)
        
        assert result.type == CommandType.ACTION
        assert result.action == "open_application"
        assert result.parameters["target"] == "chrome"
    
    def test_parse_json_query(self, parser):
        """Test parsing JSON query response."""
        response = '''{
            "type": "query",
            "response": "Python is a programming language."
        }'''
        
        result = parser.parse(response)
        
        assert result.type == CommandType.QUERY
        assert "Python" in result.response
    
    def test_parse_conversation(self, parser):
        """Test parsing conversational response."""
        response = "Hello! How can I help you today?"
        
        result = parser.parse(response)
        
        assert result.type == CommandType.CONVERSATION
        assert "Hello" in result.response
    
    def test_parse_code_block(self, parser):
        """Test parsing JSON in code block."""
        response = '''```json
        {
            "type": "action",
            "action": "set_volume",
            "parameters": {"level": 50}
        }
        ```'''
        
        result = parser.parse(response)
        
        assert result.type == CommandType.ACTION
        assert result.action == "set_volume"
    
    def test_parse_natural_language_open(self, parser):
        """Test parsing natural language open command."""
        response = "I'll open Chrome for you."
        
        result = parser.parse(response)
        
        assert result.type == CommandType.ACTION
        assert result.action == "open_application"
    
    def test_parse_natural_language_search(self, parser):
        """Test parsing natural language search command."""
        response = "Let me search for that information."
        
        result = parser.parse(response)
        
        assert result.type == CommandType.ACTION
        assert result.action == "web_search"
    
    def test_extract_application_name(self, parser):
        """Test application name extraction."""
        text = "Open Google Chrome"
        
        result = parser.parse_application_name(text)
        
        assert "chrome" in result.lower()
    
    def test_extract_file_path(self, parser):
        """Test file path extraction."""
        text = "Read the file ~/Documents/notes.txt"
        
        result = parser.parse_file_path(text)
        
        assert "notes.txt" in result
    
    def test_extract_url(self, parser):
        """Test URL extraction."""
        text = "Visit https://example.com"
        
        result = parser.parse_url(text)
        
        assert "example.com" in result
    
    def test_validate_safe_command(self, parser):
        """Test validation of safe command."""
        command = ParsedCommand(
            type=CommandType.ACTION,
            action="open_application",
            parameters={"target": "chrome"}
        )
        
        is_valid, error = parser.validate_command(command)
        
        assert is_valid
        assert error == ""
    
    def test_validate_dangerous_command(self, parser):
        """Test validation of dangerous command."""
        command = ParsedCommand(
            type=CommandType.ACTION,
            action="execute_shell",
            parameters={"command": "rm -rf /"}
        )
        
        is_valid, error = parser.validate_command(command)
        
        assert not is_valid
        assert "confirmation" in error.lower()


class TestCommandType:
    """Test cases for CommandType enum."""
    
    def test_command_type_values(self):
        """Test command type values."""
        assert CommandType.ACTION.value == "action"
        assert CommandType.QUERY.value == "query"
        assert CommandType.CONVERSATION.value == "conversation"
        assert CommandType.CLARIFICATION.value == "clarification"
        assert CommandType.PLAN.value == "plan"
        assert CommandType.ERROR.value == "error"