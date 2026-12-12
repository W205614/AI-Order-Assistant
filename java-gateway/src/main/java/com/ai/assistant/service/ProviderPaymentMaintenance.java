package com.ai.assistant.service;

import jakarta.annotation.PreDestroy;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ProviderPaymentMaintenance {
  private final ProviderPaymentService payments;
  private final AtomicBoolean sweeping = new AtomicBoolean();
  private final ExecutorService worker =
      Executors.newSingleThreadExecutor(
          r -> {
            Thread thread = new Thread(r, "provider-payments");
            thread.setDaemon(true);
            return thread;
          });

  public ProviderPaymentMaintenance(ProviderPaymentService payments) {
    this.payments = payments;
  }

  @Scheduled(fixedDelay = 10000, initialDelay = 30000)
  public void sweep() {
    if (!sweeping.compareAndSet(false, true)) return;
    worker.execute(
        () -> {
          try {
            payments.processDue();
          } finally {
            sweeping.set(false);
          }
        });
  }

  @PreDestroy
  public void stopWorker() {
    worker.shutdownNow();
  }
}
