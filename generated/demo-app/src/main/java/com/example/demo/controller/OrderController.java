package com.example.demo.controller;

import com.example.demo.domain.Order;
import com.example.demo.repository.OrderRepository;
import com.example.demo.service.OrderService;
import com.example.demo.workflow.OrderFlowOrchestrator;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    @Autowired
    private OrderRepository repository;
    @Autowired
    private OrderService service;
    @Autowired
    private OrderFlowOrchestrator orderFlowOrchestrator;

    @PostMapping("/{id}/payOrder")
    public ResponseEntity<Void> payOrder(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        service.payOrder(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }

    @PostMapping("/{id}/viewOrder")
    public ResponseEntity<Void> viewOrder(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        service.viewOrder(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }

    @PostMapping("/{id}/scenario/orderFlow")
    public ResponseEntity<Void> orderFlow(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        orderFlowOrchestrator.orderFlow(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }
}
