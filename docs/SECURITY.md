# AURA Security Documentation

## Security Model

AURA operates with a defense-in-depth security model, implementing multiple layers of protection to ensure safe operation on user systems.

## Threat Landscape

### Identified Threats

| Threat | Severity | Description |
|--------|----------|-------------|
| Malicious Command Execution | Critical | User tricked into executing harmful commands |
| Unauthorized File Access | High | Assistant accesses sensitive files |
| API Key Exposure | High | Cloud service credentials leaked |
| Privilege Escalation | High | Assistant gains elevated permissions |
| Network Exfiltration | Medium | Data sent to unauthorized endpoints |
| Eavesdropping | Medium | Audio captured without consent |
| Prompt Injection | Medium | LLM manipulated via crafted input |

## Security Architecture

### Layer 1: Input Validation

**Location**: CommandParser

```python
# Validates all inputs before processing
def validate_command(self, command: ParsedCommand) -> tuple[bool, str]:
    dangerous_actions = ["delete_file", "execute_shell", "system_shutdown"]
    if command.action in dangerous_actions:
        return False, "Action requires confirmation"
```

**Protections**:
- Command blocklist
- Path validation
- Parameter sanitization
- Pattern matching for dangerous inputs

### Layer 2: Action Validation

**Location**: ActionExecutor

```python
# Blocked commands pattern
blocked_patterns = [
    'rm -rf /',
    'format',
    'del /f /s /q c:',
    'rd /s /q c:',
    '> /dev/sda',
    'mkfs',
    'dd if='
]
```

**Protections**:
- Command blocklist
- Path restrictions
- Execution timeouts
- Resource limits

### Layer 3: User Confirmation

**Location**: AURACore._confirm_action()

```python
def _confirm_action(self, action: str, params: dict) -> bool:
    confirm_text = f"This will {action}. Proceed?"
    # Require explicit user confirmation
    response = input("(yes/no): ").lower().strip()
    return response in ("yes", "y")
```

**Confirmation Required For**:
- File deletion
- System shutdown/restart
- Shell command execution
- Software installation
- Network changes

### Layer 4: File System Restrictions

**Location**: FileActionHandler

```python
# Allowed directories whitelist
allowed_directories = [
    "~/Documents",
    "~/Downloads",
    "~/Desktop",
    "~/Music",
    "~/Pictures"
]

def _is_allowed_path(self, path: Path) -> bool:
    path_str = str(path)
    for allowed in self.allowed_dirs:
        if path_str.startswith(allowed):
            return True
    return False
```

### Layer 5: API Key Security

**Location**: Config + Keyring

```yaml
# Configuration (no hardcoded keys)
llm:
  openai:
    api_key: ${OPENAI_API_KEY}  # From environment
```

```python
# Secure storage
import keyring
keyring.set_password("aura", "openai_api_key", api_key)
```

**Protections**:
- Environment variable substitution
- Keyring integration
- No key logging
- Encrypted storage

## Security Features

### Command Sandboxing (Future)

```python
# Planned: Execute commands in restricted environment
with Sandbox() as sb:
    result = sb.execute(command, 
        allowed_paths=['~/Documents'],
        network=False,
        max_duration=30
    )
```

### Audit Logging

All actions are logged with:
- Timestamp
- User input
- Action taken
- Parameters
- Result

```python
self._connection.execute(
    """INSERT INTO task_log 
       (timestamp, task_type, description, status, result)
       VALUES (?, ?, ?, ?, ?)""",
    (time.time(), action, description, status, result)
)
```

### Privacy Controls

```yaml
security:
  collect_analytics: false      # No telemetry
  local_processing_only: true   # Default to local
  cloud_fallback: false         # No cloud without consent
```

## Secure Configuration

### Default Security Settings

```yaml
security:
  sandbox_enabled: true
  max_command_length: 1000
  require_confirmation_for:
    - delete
    - modify_system
    - install
    - uninstall
    - network_change
  
  encrypt_api_keys: true
  key_storage: "keyring"
  
  collect_analytics: false
  local_processing_only: true
  cloud_fallback: false
```

### Environment Variables

```bash
# API Keys (never commit these)
export OPENAI_API_KEY="sk-..."
export ANTHROPIC_API_KEY="sk-ant-..."
export ELEVENLABS_API_KEY="..."
export PORCUPINE_ACCESS_KEY="..."
```

## Security Checklist

### For Developers

- [ ] No hardcoded credentials
- [ ] Input validation on all user inputs
- [ ] Path traversal protection
- [ ] Command injection prevention
- [ ] Secure random number generation
- [ ] Proper error handling (no info leakage)
- [ ] Dependency vulnerability scanning

### For Users

- [ ] Use strong API keys
- [ ] Enable confirmation prompts
- [ ] Review allowed directories
- [ ] Monitor task logs
- [ ] Keep software updated
- [ ] Use local LLM when possible

## Incident Response

### Security Incident Types

1. **Unauthorized Action Executed**
   - Check task logs
   - Revoke API keys if cloud was used
   - Review confirmation settings

2. **Suspicious Network Activity**
   - Disable cloud features
   - Check firewall logs
   - Review configured endpoints

3. **File System Breach**
   - Review allowed directories
   - Check file access logs
   - Restore from backup if needed

### Reporting Security Issues

1. Do not open public issues for security bugs
2. Email security concerns to: security@aura-assistant.dev
3. Include reproduction steps
4. Allow 30 days for response

## Security Testing

### Automated Tests

```python
def test_dangerous_command_blocked():
    result = executor.execute("execute_shell", 
        {"command": "rm -rf /"})
    assert not result.success

def test_path_traversal_prevented():
    result = file_handler.read_file("../../../etc/passwd")
    assert not result.success
```

### Penetration Testing

- Command injection attempts
- Path traversal attempts
- API key extraction
- Privilege escalation
- Network interception

## Compliance

### Data Protection

- No personal data collection by default
- Local storage only
- User control over all data
- Right to deletion (clear memory)

### Regulations

- GDPR: User data control
- CCPA: Transparency in data use
- SOC 2: Security controls (future)

## Security Roadmap

### Version 1.0
- [x] Command blocklist
- [x] Path restrictions
- [x] User confirmation
- [x] Secure key storage

### Version 1.1
- [ ] Command sandboxing
- [ ] Network policy enforcement
- [ ] Enhanced audit logging
- [ ] Vulnerability scanning

### Version 1.2
- [ ] SELinux/AppArmor profiles
- [ ] Containerized execution
- [ ] Hardware security module support
- [ ] Security dashboard

## Best Practices

### For Deployment

1. Run with least privileges
2. Use dedicated user account
3. Enable audit logging
4. Regular security updates
5. Monitor system logs

### For Configuration

1. Review all allowed directories
2. Set appropriate confirmation levels
3. Use local LLM when possible
4. Rotate API keys regularly
5. Disable unused features

## References

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [CWE Top 25](https://cwe.mitre.org/top25/)
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework)

---

*Security is a continuous process. This document is updated regularly to reflect new threats and mitigations.*