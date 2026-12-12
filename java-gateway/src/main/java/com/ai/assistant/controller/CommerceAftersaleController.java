package com.ai.assistant.controller;

import static com.ai.assistant.service.CommerceTypes.*;

import com.ai.assistant.service.*;
import com.ai.assistant.vo.Result;
import java.util.*;
import org.springframework.web.bind.annotation.*;

@RestController
public class CommerceAftersaleController {
  private final CommerceAftersaleService refunds;

  public CommerceAftersaleController(CommerceAftersaleService refunds) {
    this.refunds = refunds;
  }

  @GetMapping("/aftersales")
  public Result<?> refunds(
      @RequestParam(defaultValue = "all") String scope,
      @RequestParam(defaultValue = "1") int page,
      @RequestParam(required = false) Integer pageSize) {
    return Result.success(refunds.list(scope, page, pageSize));
  }

  public record RefundPreview(long orderId, List<RefundItem> items) {}

  @PostMapping("/aftersales/preview")
  public Result<?> previewRefund(@RequestBody RefundPreview x) {
    return Result.success(refunds.preview(x.orderId(), x.items()));
  }

  @PostMapping("/aftersales")
  public Result<?> apply(@RequestBody RefundInput x) {
    return Result.success(refunds.apply(x));
  }

  @PostMapping("/aftersales/{id}/dispute")
  public Result<?> dispute(@PathVariable String id, @RequestBody Map<String, String> body) {
    refunds.dispute(id, body.get("reason"));
    return Result.success(null);
  }

  @GetMapping({"/admin/aftersales", "/platform/aftersales"})
  public Result<?> managedRefunds(
      @RequestParam(defaultValue = "all") String scope,
      @RequestParam(defaultValue = "1") int page,
      @RequestParam(required = false) Integer pageSize) {
    return Result.success(refunds.list(scope, page, pageSize));
  }

  @GetMapping("/platform/aftersales/{id}")
  public Result<?> platformAftersale(@PathVariable String id) {
    return Result.success(refunds.platformDetail(id));
  }

  @PostMapping({"/admin/aftersales/{id}/decision", "/platform/aftersales/{id}/decision"})
  public Result<?> decision(@PathVariable String id, @RequestBody DecisionInput x) {
    refunds.decide(id, x);
    return Result.success(null);
  }
}
