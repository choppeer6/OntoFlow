package com.example.demo.service;

import com.example.demo.domain.Order;
import com.example.demo.domain.OrderStatus;
import java.math.BigDecimal;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.retry.annotation.Retryable;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private static final Logger logger = LoggerFactory.getLogger(OrderService.class);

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
        
        target.setStatus(OrderStatus.PAID);
        logger.info("Order {} paid successfully", target.getId());
        
        // Event publication hook
        // publish OrderPaidEvent
    }


    @PreAuthorize("hasAnyAuthority('Customer')")
    @Transactional
    public void viewOrder(Order target) {
        if (target == null) {
            throw new IllegalArgumentException("target must not be null");
        }
        
        String maskedPayerName = maskPayerName(target.getPayerName());
        logger.info("Viewing order {}: totalAmount={}, payerName={}", target.getId(), target.getTotalAmount(), maskedPayerName);
        // TODO: 查询订单，并将订单的敏感信息（如 payerName）做脱敏处理后返回 DTO。
    }

    private String maskPayerName(String name) {
        if (name == null || name.length() <= 2) {
            return (name == null) ? null : name.substring(0, 1) + "***";
        }
        return name.substring(0, 1) + "****" + name.substring(name.length() - 1);
    }
}
