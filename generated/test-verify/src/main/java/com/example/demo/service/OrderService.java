package com.example.demo.service;

import com.example.demo.entity.Order;
import com.example.demo.entity.OrderStatus;
import java.math.BigDecimal;
import org.springframework.retry.annotation.Retryable;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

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
        // [AI 自动生成] 默认占位逻辑
        System.out.println("Executing AI generated business logic...");
        target.setStatus(OrderStatus.PAID);
        
        // Event publication hook
        // publish OrderPaidEvent
    }


    @PreAuthorize("hasAnyAuthority('Customer')")
    @Transactional
    public void viewOrder(Order target) {
        if (target == null) {
            throw new IllegalArgumentException("target must not be null");
        }
        // [AI 自动生成] 默认占位逻辑
        System.out.println("Executing AI generated business logic...");
    }

}
