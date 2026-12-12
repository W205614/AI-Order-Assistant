package com.ai.assistant.controller;

import static com.ai.assistant.service.CommerceTypes.*;

import com.ai.assistant.service.*;
import com.ai.assistant.vo.Result;
import org.springframework.web.bind.annotation.*;

@RestController
public class CommerceCouponController {
  private final CommerceCouponService coupons;

  public CommerceCouponController(CommerceCouponService coupons) {
    this.coupons = coupons;
  }

  @GetMapping("/coupons")
  public Result<?> campaigns() {
    return Result.success(coupons.campaigns());
  }

  @GetMapping("/coupons/mine")
  public Result<?> myCoupons() {
    return Result.success(coupons.mine());
  }

  @PostMapping("/coupons/{id}/claim")
  public Result<?> claim(@PathVariable long id) {
    return Result.success(coupons.claim(id));
  }

  @GetMapping({"/admin/coupons", "/platform/coupons"})
  public Result<?> managedCoupons() {
    return Result.success(coupons.managed());
  }

  @PostMapping({"/admin/coupons", "/platform/coupons"})
  public Result<?> campaign(@RequestBody CouponInput x) {
    return Result.success(coupons.create(x));
  }

  public record EnabledInput(boolean enabled) {}

  @PutMapping({"/admin/coupons/{id}/enabled", "/platform/coupons/{id}/enabled"})
  public Result<?> campaignEnabled(@PathVariable long id, @RequestBody EnabledInput x) {
    coupons.enabled(id, x.enabled());
    return Result.success(null);
  }
}
