package com.ai.assistant.controller;

import static com.ai.assistant.service.CommerceTypes.*;

import com.ai.assistant.service.*;
import com.ai.assistant.vo.Result;
import org.springframework.web.bind.annotation.*;

@RestController
public class CampusCommerceController {
  private final CommerceQuoteService quotes;
  private final CommerceCheckoutService checkouts;

  @org.springframework.beans.factory.annotation.Autowired(required = false)
  private ProviderPaymentService providerPayments;

  @org.springframework.beans.factory.annotation.Value("${payment.mode:SIMULATED}")
  private String paymentMode = "SIMULATED";

  public CampusCommerceController(CommerceQuoteService quotes, CommerceCheckoutService checkouts) {
    this.quotes = quotes;
    this.checkouts = checkouts;
  }

  @GetMapping("/checkouts")
  public Result<?> checkouts(
      @RequestParam(defaultValue = "all") String scope,
      @RequestParam(defaultValue = "1") int page,
      @RequestParam(defaultValue = "100") int pageSize,
      @RequestParam(required = false) String shop,
      @RequestParam(required = false) String status,
      @RequestParam(required = false) java.time.LocalDate from,
      @RequestParam(required = false) java.time.LocalDate to) {
    return Result.success(
        checkouts.list(scope, page, pageSize,
            new CommerceCheckoutService.HistoryFilter(shop, status, from, to))
            .stream().map(CheckoutResponses::summary).toList());
  }

  @PostMapping("/checkouts/quotes")
  public Result<?> quote(@RequestBody QuoteInput x) {
    return Result.success(quotes.quote(x));
  }

  @PostMapping("/checkouts/confirm")
  public Result<?> confirm(
      @RequestBody ConfirmInput x, @RequestHeader("Idempotency-Key") String key) {
    return Result.success(CheckoutResponses.detail(checkouts.confirm(x, key)));
  }

  @GetMapping("/checkouts/{id}")
  public Result<?> checkout(@PathVariable String id) {
    return Result.success(CheckoutResponses.detail(checkouts.detail(id)));
  }

  @PostMapping("/checkouts/{id}/pay")
  public Result<?> pay(@PathVariable String id) {
    if ("WECHAT_PARTNER".equals(paymentMode))
      return Result.success(
          providerPayments.create(
              new ProviderPaymentService.Input("CHECKOUT", id, "NATIVE"), "127.0.0.1"));
    return Result.success(checkouts.pay(id));
  }

  @PostMapping("/checkouts/{id}/close")
  public Result<?> close(@PathVariable String id) {
    return Result.success(checkouts.close(id));
  }

  @PostMapping("/checkouts/orders/{id}/cancel")
  public Result<?> cancel(@PathVariable long id) {
    return Result.success(checkouts.cancel(id));
  }

  @GetMapping("/checkouts/orders/{id}/code")
  public Result<?> code(@PathVariable long id) {
    return Result.success(checkouts.code(id));
  }

  @PostMapping({"/admin/commerce-orders/{id}/cancel", "/platform/commerce-orders/{id}/cancel"})
  public Result<?> merchantCancel(@PathVariable long id) {
    return Result.success(checkouts.cancel(id));
  }
}
