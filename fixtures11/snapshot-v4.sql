USE `synthetic`;
CREATE TABLE `t` (`id` bigint NOT NULL AUTO_INCREMENT, `state` enum('a','b') DEFAULT 'a', `email` varchar(50) COLLATE utf8mb4_general_ci, PRIMARY KEY (`id`), UNIQUE KEY `uq_email` (`email`)) ENGINE=InnoDB;
INSERT INTO `t` VALUES (1,'a','x@y.test');
