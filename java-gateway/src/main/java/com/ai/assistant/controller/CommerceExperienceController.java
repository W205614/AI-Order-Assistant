package com.ai.assistant.controller;

import static com.ai.assistant.service.CommerceTypes.*;

import com.ai.assistant.service.*;
import com.ai.assistant.vo.Result;
import java.util.*;
import org.springframework.web.bind.annotation.*;

@RestController
public class CommerceExperienceController {
  private final CommerceExperienceService experience;
  private final CommerceFulfillmentService fulfillment;
  private final CommerceAftersaleService refunds;

  public CommerceExperienceController(
      CommerceExperienceService experience,
      CommerceFulfillmentService fulfillment,
      CommerceAftersaleService refunds) {
    this.experience = experience;
    this.fulfillment = fulfillment;
    this.refunds = refunds;
  }

  @GetMapping("/feedback")
  public Result<?> feedbacks(
      @RequestParam(defaultValue = "all") String scope,
      @RequestParam(defaultValue = "1") int page,
      @RequestParam(required = false) Integer pageSize) {
    return Result.success(experience.feedbacks(scope, page, pageSize));
  }

  @PostMapping("/feedback")
  public Result<?> feedback(@RequestBody FeedbackInput x) {
    return Result.success(experience.feedback(x));
  }

  @GetMapping({"/admin/commerce-report", "/platform/commerce-report"})
  public Result<?> report() {
    return Result.success(experience.report());
  }

  @GetMapping({"/admin/product-report", "/platform/product-report"})
  public Result<?> productReport() {
    return Result.success(experience.productReport());
  }

  @GetMapping({"/admin/feedback", "/platform/feedback"})
  public Result<?> managedFeedback(
      @RequestParam(defaultValue = "all") String scope,
      @RequestParam(defaultValue = "1") int page,
      @RequestParam(required = false) Integer pageSize) {
    return Result.success(experience.feedbacks(scope, page, pageSize));
  }

  @PostMapping({"/admin/feedback/{id}/reply", "/platform/feedback/{id}/reply"})
  public Result<?> reply(@PathVariable long id, @RequestBody Map<String, String> x) {
    experience.reply(id, x.get("reply"));
    return Result.success(null);
  }

  @GetMapping("/platform/commerce-work")
  public Result<?> platformWork() {
    return Result.success(Map.of("fulfillment", fulfillment.exceptions(),
        "aftersales", refunds.platformPending(50), "channelRefunds", experience.unresolvedRefunds()));
  }

  @GetMapping("/platform/commerce-orders/{id}")
  public Result<?> platformOrder(@PathVariable long id) {
    return Result.success(experience.platformOrder(id));
  }

  public record WorkNote(String note) {}

  @PostMapping("/platform/commerce-orders/{id}/notes")
  public Result<?> workNote(@PathVariable long id, @RequestBody WorkNote note) {
    experience.note(id, note.note());
    return Result.success();
  }
}
