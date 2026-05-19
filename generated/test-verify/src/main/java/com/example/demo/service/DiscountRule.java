package com.example.demo.service;

import com.example.demo.entity.Order;
import java.math.BigDecimal;
import org.springframework.stereotype.Component;

@Component
public class DiscountRule {

    /**
     * Expression
     * order.totalAmount > 100 ? order.totalAmount * 0.1 : 0
     */
    public BigDecimal evaluate(Order input) {
        if (input == null) {
            throw new IllegalArgumentException("input must not be null");
        }

        return input.getTotalAmount().compareTo(new BigDecimal("100")) > 0 ? input.getTotalAmount().multiply(new BigDecimal("0.1")) : BigDecimal.ZERO;
    }
}
