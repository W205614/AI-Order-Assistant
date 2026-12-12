package com.ai.assistant.controller;

import static com.ai.assistant.service.CommerceTypes.*;

import com.ai.assistant.service.*;
import com.ai.assistant.vo.Result;
import java.util.*;
import org.springframework.web.bind.annotation.*;

@RestController
public class CampusCatalogController {
  private final CampusCatalogService catalog;

  public CampusCatalogController(CampusCatalogService catalog) {
    this.catalog = catalog;
  }

  @GetMapping("/campuses")
  public Result<?> campuses() {
    return Result.success(catalog.campuses());
  }

  @GetMapping({"/admin/campus-options", "/platform/campus-options"})
  public Result<?> campusOptions() {
    return Result.success(catalog.allCampuses());
  }

  @GetMapping("/campuses/{campus}/merchants")
  public Result<?> shops(@PathVariable long campus) {
    return Result.success(catalog.shops(campus));
  }

  @GetMapping("/campus-browse/campuses")
  public Result<?> publicCampuses() {
    return Result.success(catalog.campuses());
  }

  @GetMapping("/campus-browse/campuses/{campus}/shops")
  public Result<?> publicShops(@PathVariable long campus) {
    return Result.success(catalog.shops(campus));
  }

  @GetMapping("/campus-browse/campuses/{campus}/menu")
  public Result<?> publicMenu(
      @PathVariable long campus,
      @RequestParam(required = false) Long merchant,
      @RequestParam(defaultValue = "") String keyword) {
    return Result.success(catalog.browse(campus, merchant, keyword));
  }

  @GetMapping("/campus-menu/{merchant}")
  public Result<?> menu(@PathVariable long merchant) {
    return Result.success(catalog.catalog(merchant));
  }

  @PostMapping("/platform/campuses")
  public Result<?> campus(@RequestBody Map<String, String> x) {
    return Result.success(catalog.campus(x.get("name")));
  }

  @PutMapping("/platform/campuses/{id}")
  public Result<?> campusEnabled(@PathVariable long id, @RequestBody Map<String, Boolean> x) {
    catalog.campusEnabled(id, Boolean.TRUE.equals(x.get("enabled")));
    return Result.success(null);
  }

  @GetMapping("/admin/skus")
  public Result<?> skus() {
    return Result.success(catalog.manageProducts());
  }

  @PostMapping("/admin/skus")
  public Result<?> sku(@RequestBody SkuInput x) {
    return Result.success(catalog.sku(null, x));
  }

  @PutMapping("/admin/skus/{id}")
  public Result<?> sku(@PathVariable long id, @RequestBody SkuInput x) {
    return Result.success(catalog.sku(id, x));
  }

  public record StockInput(long expectedVersion, int delta, String requestKey) {}

  @PostMapping("/admin/skus/{id}/stock")
  public Result<?> stock(@PathVariable long id, @RequestBody StockInput x) {
    catalog.adjustStock(id, x.expectedVersion(), x.delta(), x.requestKey());
    return Result.success(null);
  }

  public record AvailabilityInput(Long expectedVersion, Boolean soldOut) {}

  @PutMapping("/admin/skus/{id}/campus-availability")
  public Result<?> campusAvailability(@PathVariable long id, @RequestBody AvailabilityInput x) {
    catalog.temporaryAvailability(id, x.expectedVersion(), x.soldOut());
    return Result.success();
  }

  @GetMapping("/admin/bundles")
  public Result<?> bundles() {
    return Result.success(catalog.bundles());
  }

  @PostMapping("/admin/bundles")
  public Result<?> bundle(@RequestBody BundleInput x) {
    return Result.success(catalog.bundle(null, x));
  }

  @PutMapping("/admin/bundles/{id}")
  public Result<?> bundle(@PathVariable long id, @RequestBody BundleInput x) {
    return Result.success(catalog.bundle(id, x));
  }
}
