package com.ai.assistant.service;

import static com.ai.assistant.service.CommerceSupport.*;

import com.ai.assistant.service.CommerceCheckoutService.HistoryFilter;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;

final class CheckoutQueries {
  private final JdbcTemplate db;

  CheckoutQueries(JdbcTemplate db) {
    this.db = db;
  }

  List<Map<String, Object>> list(String scope, int page, int pageSize, HistoryFilter history) {
    check(page >= 1 && page <= 1000000 && pageSize >= 1 && pageSize <= 100, "结算分页参数无效");
    check(Set.of("all", "active", "history").contains(scope), "结算范围无效");
    String active =
        "(c.status='UNPAID' OR EXISTS(SELECT 1 FROM orders o WHERE o.checkout_id=c.id"
            + " AND (o.fulfillment_status IN ('PENDING_ACCEPTANCE','ACCEPTED','PREPARING','READY','DELIVERING')"
            + " OR o.refund_pending_amount>0 OR EXISTS(SELECT 1 FROM aftersale a"
            + " WHERE a.order_id=o.id AND a.status IN ('PENDING','DISPUTED','REFUNDING')))))";
    String filter = switch (scope) {
      case "active" -> " AND " + active;
      case "history" -> " AND NOT " + active;
      default -> "";
    };
    var args = new ArrayList<Object>();
    args.add(user());
    var where = new StringBuilder(filter);
    boolean filterShop = history.shop() != null && !history.shop().isBlank();
    boolean filterStatus = history.status() != null && !history.status().isEmpty();
    if (filterShop || filterStatus) {
      where.append(" AND EXISTS(SELECT 1 FROM orders o");
      if (filterShop) where.append(" JOIN merchant m ON m.id=o.merchant_id");
      where.append(" WHERE o.checkout_id=c.id");
      if (filterShop) {
        check(history.shop().length() <= 100, "店铺名称最多100个字符");
        where.append(" AND LOCATE(?,m.name)>0");
        args.add(history.shop().strip());
      }
      if (filterStatus) {
        check(Set.of("COMPLETED", "CANCELLED", "CLOSED", "UNDELIVERABLE").contains(history.status()), "历史订单状态无效");
        where.append(" AND o.fulfillment_status=?");
        args.add(history.status());
      }
      where.append(")");
    }
    check(history.from() == null || history.to() == null || !history.from().isAfter(history.to()),
        "开始日期不能晚于结束日期");
    if (history.from() != null) {
      where.append(" AND c.created_at>=?");
      args.add(history.from().atStartOfDay());
    }
    if (history.to() != null) {
      where.append(" AND c.created_at<=?");
      args.add(history.to().atTime(23, 59, 59));
    }
    args.add(pageSize);
    args.add((long) (page - 1) * pageSize);
    return db.queryForList(
        "SELECT " + CheckoutResponses.CHECKOUT_COLUMNS
            + ",(SELECT GROUP_CONCAT(DISTINCT m.name ORDER BY m.name SEPARATOR '、') FROM orders o"
            + " JOIN merchant m ON m.id=o.merchant_id WHERE o.checkout_id=c.id) merchant_names"
            + ",(SELECT GROUP_CONCAT(DISTINCT o.fulfillment_status ORDER BY o.fulfillment_status"
            + " SEPARATOR ',') FROM orders o WHERE o.checkout_id=c.id) fulfillment_statuses"
            + " FROM checkout c WHERE c.user_id=?" + where
            + " ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?",
        args.toArray());
  }

  Map<String, Object> detail(String id) {
    var c =
        one(
            db,
            "SELECT "
                + CheckoutResponses.CHECKOUT_COLUMNS
                + ",(SELECT p.status FROM provider_payment p WHERE p.source_type='CHECKOUT'"
                + " AND p.source_id=checkout.id AND p.user_id=checkout.user_id) channel_status"
                + ",(SELECT p.id FROM provider_payment p WHERE p.source_type='CHECKOUT'"
                + " AND p.source_id=checkout.id AND p.user_id=checkout.user_id) channel_session"
                + " FROM checkout WHERE id=? AND user_id=?",
            id,
            user());
    var orders =
        db.queryForList(
            "SELECT "
                + CheckoutResponses.columns("o", CheckoutResponses.ORDER_COLUMNS)
                + ",m.name merchant_name,o.pickup_point,t.status delivery_status,"
                + " GREATEST(o.create_time,COALESCE(t.updated_at,o.create_time),"
                + " COALESCE((SELECT MAX(e.created_at) FROM commerce_event e WHERE e.user_id=o.user_id"
                + " AND ((e.merchant_id=o.merchant_id AND e.resource_id=CAST(o.id AS CHAR)"
                + " AND (e.kind LIKE 'FULFILLMENT_%' OR e.kind='ORDER_CANCELLED'))"
                + " OR (e.resource_id=o.checkout_id AND e.kind IN ('CHECKOUT_PAID','CHECKOUT_CLOSED')))),"
                + " o.create_time)) progress_updated_at"
                + " FROM orders o JOIN merchant m ON m.id=o.merchant_id"
                + " LEFT JOIN delivery_task t ON t.order_id=o.id"
                + " WHERE o.checkout_id=? AND o.user_id=? ORDER BY o.id",
            id,
            user());
    for (var o : orders) {
      o.put(
          "items",
          db.queryForList(
              "SELECT "
                  + CheckoutResponses.columns("i", CheckoutResponses.ITEM_COLUMNS)
                  + ",(SELECT COUNT(*) FROM order_unit u WHERE u.order_item_id=i.id AND"
                  + " u.status='AVAILABLE') refundable_quantity FROM order_item i WHERE order_id=?"
                  + " ORDER BY id",
              id(o, "id")));
      o.put(
          "aftersales",
          db.queryForList(
              "SELECT "
                  + CheckoutResponses.AFTERSALE_COLUMNS
                  + " FROM aftersale WHERE order_id=? ORDER BY created_at,id",
              id(o, "id")));
    }
    c.put("orders", orders);
    return c;
  }
}
