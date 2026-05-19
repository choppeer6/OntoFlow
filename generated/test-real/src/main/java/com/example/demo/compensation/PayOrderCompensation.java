package com.example.demo.compensation;

import com.example.demo.domain.Order;
import com.example.demo.domain.OrderStatus;
import com.example.demo.repository.OrderRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

@Component
public class PayOrderCompensation {

    private static final Logger log = LoggerFactory.getLogger(PayOrderCompensation.class);

    @Autowired
    private OrderRepository orderRepository;

    /**
     * On Failure
     * RefundPayment
     * RestoreOrderState
     */
    public void compensatePayOrder() {
        log.info("Starting compensation for PayOrder");

        // compensation action: RefundPayment
        // Normally we would call a payment service to refund the payment.
        // Here we log a placeholder and assume external integration.
        try {
            // Simulate refund logic (replace with actual refund service call)
            log.info("RefundPayment: initiating refund (placeholder)");
            // In real system: paymentService.refund(order.getPaymentId());
        } catch (Exception e) {
            log.error("RefundPayment failed", e);
        }

        // compensation action: RestoreOrderState
        // We need to revert the order status back to DRAFT.
        // Without a specific order ID, we demonstrate with a placeholder.
        try {
            // In real scenario, the order ID would be passed via context or event.
            // For demonstration, we attempt to restore the most recent order that is PAID.
            // This is a fallback; ideally we should know the exact order.
            orderRepository.findTopByStatusOrderByCreatedAtDesc(OrderStatus.PAID)
                    .ifPresent(order -> {
                        log.info("RestoreOrderState: restoring order {} from PAID to DRAFT", order.getId());
                        order.setStatus(OrderStatus.DRAFT);
                        orderRepository.save(order);
                    });
            // If no order found, log a warning
            log.warn("RestoreOrderState: no PAID order found to restore (context missing)");
        } catch (Exception e) {
            log.error("RestoreOrderState failed", e);
        }

        log.info("Compensation for PayOrder completed");
    }
}
