"""Shared server access helpers: same-origin requests and optional team Basic auth."""
import base64,hmac,os
from urllib.parse import urlsplit

def authorized(header):
 password=os.environ.get('LABFIT_ACCESS_PASSWORD','')
 if not password:return True
 try:
  scheme,encoded=(header or '').split(' ',1)
  if scheme.lower()!='basic':return False
  user,provided=base64.b64decode(encoded,validate=True).decode().split(':',1)
  return hmac.compare_digest(user.encode(),b'labfit') and hmac.compare_digest(provided.encode(),password.encode())
 except (ValueError,UnicodeError):return False

def allowed_origin(origin,host):
 if not origin:return True
 try:
  value=urlsplit(origin);server=urlsplit('//'+(host or ''))
  if value.scheme not in {'http','https'} or not value.hostname or value.username or value.password:return False
  if value.netloc==server.netloc:return True
  if value.hostname in {'localhost','127.0.0.1'} and server.hostname in {'localhost','127.0.0.1'}:return True
  configured={s.strip().rstrip('/') for s in os.environ.get('LABFIT_ALLOWED_ORIGINS','').split(',') if s.strip()}
  return origin.rstrip('/') in configured
 except ValueError:return False
