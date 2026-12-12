package com.ai.assistant.controller;

import static com.ai.assistant.service.CommerceTypes.*;

import com.ai.assistant.security.UserContext;
import com.ai.assistant.service.*;
import com.ai.assistant.vo.Result;
import java.util.*;
import org.springframework.web.bind.annotation.*;

@RestController
public class CommerceFulfillmentController {
  private final CommerceFulfillmentService fulfillment;

  public CommerceFulfillmentController(CommerceFulfillmentService fulfillment) {
    this.fulfillment = fulfillment;
  }

  @GetMapping("/reservations/{merchant}")
  public Result<?> slots(@PathVariable long merchant) {
    return Result.success(fulfillment.slots(merchant));
  }

  @GetMapping("/admin/commerce-orders")
  public Result<?> merchantOrders(
      @RequestParam(defaultValue = "all") String scope,
      @RequestParam(defaultValue = "1") int page,
      @RequestParam(defaultValue = "100") int pageSize) {
    return Result.success(fulfillment.orders(scope, page, pageSize));
  }

  @PostMapping("/admin/commerce-orders/{id}/transition")
  public Result<?> transition(@PathVariable long id, @RequestBody Transition x) {
    fulfillment.transition(id, x);
    return Result.success(null);
  }

  @PostMapping("/admin/reservations")
  public Result<?> slot(@RequestBody SlotInput x) {
    return Result.success(fulfillment.slot(x));
  }

  @GetMapping("/admin/reservation-slots")
  public Result<?> managedSlots() {
    UserContext.requireRole("OWNER", "STAFF");
    return Result.success(fulfillment.slots(UserContext.merchantId()));
  }

  @DeleteMapping("/admin/reservations/{id}")
  public Result<?> disableSlot(@PathVariable long id) {
    fulfillment.disableSlot(id);
    return Result.success(null);
  }

  @GetMapping("/platform/delivery-tasks")
  public Result<?> tasks(
      @RequestParam(defaultValue = "all") String scope,
      @RequestParam(defaultValue = "1") int page,
      @RequestParam(defaultValue = "200") int pageSize,
      @RequestParam(required = false) Long order) {
    return Result.success(fulfillment.platformTasks(scope, page, pageSize, order));
  }

  @PostMapping("/platform/delivery-tasks/{id}/assign")
  public Result<?> assign(@PathVariable long id, @RequestBody AssignInput x) {
    fulfillment.assign(id, x);
    return Result.success(null);
  }

  @PostMapping("/platform/delivery-tasks/{id}/close-undeliverable")
  public Result<?> closeUndeliverable(@PathVariable long id, @RequestBody DeliveryClosure input) {
    fulfillment.closeDelivery(id, input);
    return Result.success(null);
  }

  @PostMapping("/platform/verification/{id}/unlock")
  public Result<?> unlock(@PathVariable long id) {
    fulfillment.resetVerification(id);
    return Result.success(null);
  }

  @GetMapping("/platform/commerce-exceptions")
  public Result<?> exceptions() {
    return Result.success(fulfillment.exceptions());
  }

  @GetMapping("/delivery-tasks")
  public Result<?> riderTasks(
      @RequestParam(defaultValue = "all") String scope,
      @RequestParam(defaultValue = "1") int page,
      @RequestParam(defaultValue = "200") int pageSize) {
    return Result.success(fulfillment.tasks(scope, page, pageSize));
  }

  @PostMapping("/delivery-tasks/{id}/claim")
  public Result<?> riderClaim(@PathVariable long id, @RequestBody Map<String, Long> x) {
    fulfillment.claim(id, x.getOrDefault("expectedVersion", 0L));
    return Result.success(null);
  }

  @PostMapping("/delivery-tasks/{id}/transition")
  public Result<?> riderTransition(@PathVariable long id, @RequestBody Transition x) {
    fulfillment.riderTransition(id, x);
    return Result.success(null);
  }
}
