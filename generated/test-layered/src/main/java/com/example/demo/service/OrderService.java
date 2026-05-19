package com.example.demo.service;

import com.example.demo.entity.Order;
import com.example.demo.entity.OrderStatus;
import java.math.BigDecimal;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.retry.annotation.Retryable;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private static final Logger log = LoggerFactory.getLogger(OrderService.class);

    /**
     * Preconditions
     * status == OrderStatus.DRAFT
     * totalAmount > 0
     * payerName != null
     */
    /**
     * Postconditions
     * status == OrderStatus.PAID
     */
    /**
     * Emits
     * OrderPaidEvent
     */
    @PreAuthorize("hasAnyAuthority('Customer')")
    @Retryable(maxAttempts = 3)
    @Transactional(timeout = 3)
    public void payOrder(Order target) {
        if (target == null) {
            throw new IllegalArgumentException("target must not be null");
        }
        if (!(target.getStatus() == OrderStatus.DRAFT)) {
            throw new IllegalStateException("Precondition failed: status == OrderStatus.DRAFT");
        }
        if (!(target.getTotalAmount().compareTo(BigDecimal.ZERO) > 0)) {
            throw new IllegalStateException("Precondition failed: totalAmount > 0");
        }
        if (!(target.getPayerName() != null)) {
            throw new IllegalStateException("Precondition failed: payerName != null");
        }
        
        log.info("Executing payment for order id={}, totalAmount={}, payerName={}", 
                 target.getId(), target.getTotalAmount(), target.getPayerName());
        target.setStatus(OrderStatus.PAID);
        // publish OrderPaidEvent
        log.info("Order {} paid successfully, status updated to PAID", target.getId());
    }


    @PreAuthorize("hasAnyAuthority('Customer')")
    @Transactional
    public void viewOrder(Order target) {
        if (target == null) {
            throw new IllegalArgumentException("target must not be null");
        }
        
        // 脱敏处理 payerName
        String payerName = target.getPayerName();
        String maskedPayerName;
        if (payerName != null && payerName.length() >= 2) {
            maskedPayerName = payerName.substring(0, 2) + "****";
        } else {
            maskedPayerName = "****";
        }
        log.info("Viewing order id={}, payerName={}", target.getId(), maskedPayerName);
    }

}
