USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` varchar(50) COLLATE utf8mb4_general_ci, UNIQUE KEY `uq_email` (`email`)) ENGINE=InnoDB;
INSERT INTO `t` VALUES (1,'a@x.test'),(2,'b@x.test');
