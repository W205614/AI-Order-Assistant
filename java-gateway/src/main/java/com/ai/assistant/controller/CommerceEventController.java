package com.ai.assistant.controller;

import com.ai.assistant.security.UserContext;
import com.ai.assistant.service.CommerceEventService;
import com.ai.assistant.vo.Result;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@RestController
public class CommerceEventController {
  private final CommerceEventService events;

  public CommerceEventController(CommerceEventService events) {
    this.events = events;
  }

  @GetMapping(value = "/me/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
  public SseEmitter stream(
      @RequestParam(defaultValue = "0") long after,
      @RequestHeader(value = "Last-Event-ID", required = false) Long last) {
    return events.subscribe(last == null ? after : last, false);
  }

  @GetMapping("/me/events/replay")
  public Result<?> replay(@RequestParam(defaultValue = "0") long after) {
    UserContext.requireRole("CUSTOMER");
    return Result.success(events.replay(UserContext.getCurrentId(), false, after));
  }

  @GetMapping(value = "/rider/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
  public SseEmitter riderEvents(@RequestParam(defaultValue = "0") long after) {
    return events.subscribe(after, true);
  }
}
