#pragma once
#include <string.h>
// Persistent SQ6RT ACL value. Exact match, never a mask or admin role.
constexpr unsigned HOME_WIFI = 65;
inline bool homeAction(const char *action) {
  return !strcmp(action,"svc wifi") || !strcmp(action,"svc status");
}
