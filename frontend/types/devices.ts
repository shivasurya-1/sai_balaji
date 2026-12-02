// Shapes returned by backend/apps/attendance/serializers_device.py.

export type DeviceProtocol = "http_push" | "mqtt";
export type DeviceType = "biometric" | "kiosk" | "mobile_app";
export type EnrollmentStatus = "pending" | "enrolled" | "failed" | "removed";

export interface Device {
  id: string;
  code: string;
  name: string;
  type: DeviceType;
  protocol: DeviceProtocol;
  branch: number | null;
  branch_name: string;
  project: string | null;
  project_code: string;
  project_name: string;
  mac_address: string | null;
  firmware_version: string;
  serial: string;
  is_active: boolean;
  last_seen_at: string | null;
  is_online: boolean;
  enrolled_count: number;
  created_at: string;
  updated_at: string;
  /** Only in the response to creating an HTTP-push device. */
  api_key?: string;
}

export interface DeviceFormPayload {
  code: string;
  name: string;
  protocol: DeviceProtocol;
  branch: number | null;
  project: string | null;
  mac_address: string;
  serial: string;
  is_active: boolean;
}

export interface DeviceEnrollment {
  id: string;
  device: string;
  employee: string;
  employee_code: string;
  employee_name: string;
  device_user_id: string;
  status: EnrollmentStatus;
  fingers_done: number;
  progress_message: string;
  enrolled_at: string | null;
  removed_at: string | null;
  note: string;
  created_at: string;
  updated_at: string;
}

export interface UnregisteredDevice {
  mac_address: string;
  last_seen_at: string;
}
