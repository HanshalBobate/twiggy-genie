export interface UserProfile {
  diet: "veg" | "jain" | "eggetarian" | "nonveg";
  allergens: string[];
  city: string | null;
  address?: string | null;
  lat?: number | null;
  lng?: number | null;
  budget_paise: number | null;
}

export interface User {
  id: number;
  email: string;
  full_name: string | null;
  is_active: boolean;
  created_at: string;
  profile: UserProfile | null;
}

export interface CartItem {
  id: number;
  dish_id: string;
  dish_name: string;
  unit_price_paise: number;
  quantity: number;
  line_total_paise: number;
}

export interface Cart {
  id: number;
  restaurant_id: string | null;
  items: CartItem[];
  subtotal_paise: number;
}

export interface ToolTrace {
  tool: string;
  status: "Running" | "Success" | "Error";
  summary: string;
  arguments?: Record<string, unknown>;
  result?: Record<string, unknown> | null;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_traces?: ToolTrace[];
}

export interface ChatSessionSummary {
  id: string;
  title: string | null;
  created_at: string;
  updated_at: string;
}

export interface PreviewItem {
  id?: number;
  dish_id: string;
  dish_name: string;
  unit_price_paise: number;
  quantity: number;
  line_total_paise: number;
}

export interface OrderPreview {
  confirmation_id: string;
  expires_at: string;
  restaurant: { id: string; name: string; city: string };
  items: PreviewItem[];
  subtotal_paise: number;
  delivery_fee_paise: number;
  total_paise: number;
  estimated_delivery_minutes: number;
  warnings: string[];
}

export interface OrderItem {
  id: number;
  dish_id: string | null;
  dish_name: string;
  unit_price_paise: number;
  quantity: number;
}

export interface Order {
  id: number;
  restaurant_id: string | null;
  status: string;
  subtotal_paise: number;
  delivery_fee_paise: number;
  total_paise: number;
  estimated_delivery_minutes: number | null;
  delivery_address: string | null;
  cancelled_at: string | null;
  cancellation_reason: string | null;
  created_at: string;
  items: OrderItem[];
}

export interface OrderStatusHistoryItem {
  status: string;
  note: string | null;
  created_at: string;
}

export interface OrderTrack {
  order: Order;
  restaurant: { id: string; name: string; city: string; cuisine: string } | null;
  status_history: OrderStatusHistoryItem[];
}
