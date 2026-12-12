package com.ai.assistant.controller;

import static com.ai.assistant.service.CommerceTypes.*;

import com.ai.assistant.service.*;
import com.ai.assistant.vo.Result;
import java.util.*;
import org.springframework.web.bind.annotation.*;

@RestController
public class CommerceCartController {
  private final CommerceCartService cart;

  public CommerceCartController(CommerceCartService cart) {
    this.cart = cart;
  }

  @GetMapping("/cart")
  public Result<?> cart() {
    return Result.success(cart.list());
  }

  @PutMapping("/cart")
  public Result<?> cart(@RequestBody CartInput x) {
    return Result.success(cart.save(x));
  }

  @PutMapping("/cart/batch")
  public Result<?> cartBatch(@RequestBody CartBatchInput x) {
    return Result.success(cart.saveBatch(x));
  }

  @DeleteMapping("/cart/{id}")
  public Result<?> deleteCart(@PathVariable long id, @RequestParam long expectedVersion) {
    cart.delete(id, expectedVersion);
    return Result.success(null);
  }

  @GetMapping("/favorites")
  public Result<?> favorites() {
    return Result.success(cart.favorites());
  }

  @PostMapping("/favorites/{type}/{id}")
  public Result<?> favorite(@PathVariable String type, @PathVariable long id) {
    cart.favorite(type, id, true);
    return Result.success(null);
  }

  @DeleteMapping("/favorites/{type}/{id}")
  public Result<?> unfavorite(@PathVariable String type, @PathVariable long id) {
    cart.favorite(type, id, false);
    return Result.success(null);
  }

  @PostMapping("/cart/reorder/{order}")
  public Result<?> reorder(@PathVariable long order) {
    return Result.success(cart.reorder(order));
  }

  @GetMapping("/cart/reorder/{order}/preview")
  public Result<?> previewReorder(@PathVariable long order) {
    return Result.success(cart.previewReorder(order));
  }

  @PostMapping("/cart/reorder/{order}/reviewed")
  public Result<?> reorderReviewed(@PathVariable long order,
      @RequestBody List<CommerceCartService.RepeatLine> items) {
    return Result.success(cart.reorderReviewed(order, items));
  }
}
